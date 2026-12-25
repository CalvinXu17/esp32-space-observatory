// SPDX-License-Identifier: GPL-2.0-only
/* c6_sdio_sdr: SDIO driver for the ESP32-C6 receive-only radio (c6_sdio_sdr firmware).
 *
 * /dev/c6_sdr0 delivers whole 16,384-byte frames, see c6sdr_proto.h. One reader at a time. While the device is open a thread asks the chip for its packet
 * length register and fetches every frame with one CMD53 of 32 blocks into a ring; closed, the driver leaves the bus alone. No card interrupt is used.
 * Counters are in /sys/class/misc/c6_sdr0/link/.
 *
 * Copyright (C) 2026 Keven Crick */
#include <linux/crc32.h>
#include <linux/delay.h>
#include <linux/kref.h>
#include <linux/kthread.h>
#include <linux/ktime.h>
#include <linux/math64.h>
#include <linux/miscdevice.h>
#include <linux/mmc/card.h>
#include <linux/mmc/host.h>
#include <linux/mmc/sdio_func.h>
#include <linux/mmc/sdio_ids.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/poll.h>
#include <linux/random.h>
#include <linux/sched.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/vmalloc.h>

#include "c6_sdr_link.h"

#define RING_FRAMES 1024	/* 16 MiB, 4 s at 4 MB/s; power of two */

static unsigned int poll_us = 300;
module_param(poll_us, uint, 0644);
MODULE_PARM_DESC(poll_us, "pause between two looks at an idle chip, microseconds (a frame lasts 4,080 or more)");

struct c6_sdr {
	struct miscdevice misc;
	struct kref ref;		/* the driver binding and the open file */
	struct mutex ctl;		/* open, release, remove */
	struct mutex reading;
	struct c6_link link;
	struct task_struct *task;
	wait_queue_head_t wait;
	u8 *ring;
	u32 head, tail;			/* free-running; head belongs to the thread, tail to the reader */
	bool open, gone;
	u64 overruns, rate;		/* frames lost because the reader was slow; bytes per second */
};

static void c6_sdr_free(struct kref *ref)
{
	struct c6_sdr *s = container_of(ref, struct c6_sdr, ref);

	vfree(s->ring);
	kfree(s->link.buf);
	kfree(s);
}

static void c6_sdr_store(struct c6_sdr *s)
{
	u32 head = s->head;

	if (head - smp_load_acquire(&s->tail) >= RING_FRAMES) {
		s->overruns++;		/* the reader sees the hole in seq */
		return;
	}
	memcpy(s->ring + (size_t)(head % RING_FRAMES) * C6SDR_FRAME_BYTES, s->link.buf, C6SDR_FRAME_BYTES);
	smp_store_release(&s->head, head + 1);
	wake_up_interruptible(&s->wait);
}

static int c6_sdr_thread(void *arg)
{
	struct c6_sdr *s = arg;
	struct c6_link *l = &s->link;
	bool synced = false;
	unsigned int quiet = 0;
	ktime_t t0 = ktime_get();
	u64 b0 = l->bytes;

	sched_set_fifo(current);
	while (!kthread_should_stop()) {
		s64 us;
		int r;

		sdio_claim_host(l->func);
		r = synced ? c6_link_fetch(l) : c6_link_resync(l);
		sdio_release_host(l->func);
		if (r < 0) {
			l->io_errors++;
			dev_warn_ratelimited(&l->func->dev, "%s failed (%d), resync\n", synced ? "read" : "resync", r);
			synced = false;
			msleep(20);
		} else if (!synced) {
			synced = true;
		} else if (r) {
			c6_link_account(l);
			c6_sdr_store(s);
			quiet = 0;
		} else if (quiet < 4) {	/* the next frame of a backlog follows within microseconds */
			quiet++;
			usleep_range(30, 60);
		} else {
			unsigned int p = clamp(READ_ONCE(poll_us), 50U, 2000U);

			usleep_range(p, p + p / 4);
		}
		us = ktime_us_delta(ktime_get(), t0);
		if (us >= USEC_PER_SEC) {
			WRITE_ONCE(s->rate, div64_u64((l->bytes - b0) * USEC_PER_SEC, us));
			t0 = ktime_get();
			b0 = l->bytes;
		}
	}
	WRITE_ONCE(s->rate, 0);
	return 0;
}

/* ---- /dev/c6_sdr0 ---- */

static int c6_sdr_open(struct inode *inode, struct file *file)
{
	struct c6_sdr *s = container_of(file->private_data, struct c6_sdr, misc);
	struct task_struct *task;
	int err = 0;

	mutex_lock(&s->ctl);
	if (s->gone) {
		err = -ENODEV;
	} else if (s->open) {
		err = -EBUSY;
	} else {
		s->head = 0;
		s->tail = 0;
		s->link.have_last = false;
		task = kthread_run(c6_sdr_thread, s, "c6_sdr");
		if (IS_ERR(task)) {
			err = PTR_ERR(task);
		} else {
			s->task = task;
			s->open = true;
			kref_get(&s->ref);
			file->private_data = s;
			stream_open(inode, file);
		}
	}
	mutex_unlock(&s->ctl);
	return err;
}

static void c6_sdr_stop(struct c6_sdr *s)	/* under ctl */
{
	if (s->task)
		kthread_stop(s->task);
	s->task = NULL;
}

static int c6_sdr_release(struct inode *inode, struct file *file)
{
	struct c6_sdr *s = file->private_data;

	mutex_lock(&s->ctl);
	c6_sdr_stop(s);
	s->open = false;
	mutex_unlock(&s->ctl);
	kref_put(&s->ref, c6_sdr_free);
	return 0;
}

static bool c6_sdr_ready(struct c6_sdr *s)
{
	return smp_load_acquire(&s->head) != s->tail || READ_ONCE(s->gone);
}

static ssize_t c6_sdr_read(struct file *file, char __user *to, size_t count, loff_t *pos)
{
	struct c6_sdr *s = file->private_data;
	ssize_t done = 0;
	int err;

	if (count < C6SDR_FRAME_BYTES)
		return -EINVAL;		/* never half a frame */
	if (mutex_lock_interruptible(&s->reading))
		return -ERESTARTSYS;
	if (!c6_sdr_ready(s)) {
		err = file->f_flags & O_NONBLOCK ? -EAGAIN : wait_event_interruptible(s->wait, c6_sdr_ready(s));
		if (err) {
			mutex_unlock(&s->reading);
			return err;
		}
	}
	while (count - done >= C6SDR_FRAME_BYTES && smp_load_acquire(&s->head) != s->tail) {
		if (copy_to_user(to + done, s->ring + (size_t)(s->tail % RING_FRAMES) * C6SDR_FRAME_BYTES, C6SDR_FRAME_BYTES)) {
			done = done ? done : -EFAULT;
			break;
		}
		smp_store_release(&s->tail, s->tail + 1);
		done += C6SDR_FRAME_BYTES;
	}
	mutex_unlock(&s->reading);
	return done ? done : -ENODEV;	/* woken without data: the card is gone */
}

static __poll_t c6_sdr_poll(struct file *file, poll_table *pt)
{
	struct c6_sdr *s = file->private_data;
	__poll_t m = 0;

	poll_wait(file, &s->wait, pt);
	if (smp_load_acquire(&s->head) != READ_ONCE(s->tail))
		m |= EPOLLIN | EPOLLRDNORM;
	if (READ_ONCE(s->gone))
		m |= EPOLLHUP | EPOLLERR;
	return m;
}

static const struct file_operations c6_sdr_fops = {
	.owner = THIS_MODULE,
	.open = c6_sdr_open,
	.release = c6_sdr_release,
	.read = c6_sdr_read,
	.poll = c6_sdr_poll,
};

/* ---- /sys/class/misc/c6_sdr0/link/ ---- */

static struct c6_sdr *c6_sdr_of(struct device *dev)
{
	return container_of((struct miscdevice *)dev_get_drvdata(dev), struct c6_sdr, misc);
}

#define C6_ATTR(name, expr)								\
static ssize_t name##_show(struct device *dev, struct device_attribute *a, char *buf)	\
{											\
	struct c6_sdr *s = c6_sdr_of(dev);						\
											\
	return sysfs_emit(buf, "%llu\n", (unsigned long long)(expr));			\
}											\
static DEVICE_ATTR_RO(name)

C6_ATTR(frames, s->link.frames);
C6_ATTR(bytes, s->link.bytes);
C6_ATTR(crc_errors, s->link.crc_errors);
C6_ATTR(bad_frames, s->link.bad_frames);
C6_ATTR(seq_gaps, s->link.seq_gaps);
C6_ATTR(frames_missing, s->link.frames_missing);
C6_ATTR(io_errors, s->link.io_errors);
C6_ATTR(resyncs, s->link.resyncs);
C6_ATTR(runs, s->link.runs);
C6_ATTR(overruns, s->overruns);
C6_ATTR(bytes_per_second, READ_ONCE(s->rate));
C6_ATTR(bus_clock_hz, s->link.func->card->host->ios.clock);
C6_ATTR(bus_width, 1U << s->link.func->card->host->ios.bus_width);

static struct attribute *c6_sdr_attrs[] = {
	&dev_attr_frames.attr, &dev_attr_bytes.attr, &dev_attr_crc_errors.attr, &dev_attr_bad_frames.attr, &dev_attr_seq_gaps.attr,
	&dev_attr_frames_missing.attr, &dev_attr_io_errors.attr, &dev_attr_resyncs.attr, &dev_attr_runs.attr, &dev_attr_overruns.attr,
	&dev_attr_bytes_per_second.attr, &dev_attr_bus_clock_hz.attr, &dev_attr_bus_width.attr, NULL
};
static const struct attribute_group c6_sdr_group = { .name = "link", .attrs = c6_sdr_attrs };
static const struct attribute_group *c6_sdr_groups[] = { &c6_sdr_group, NULL };

/* ---- SDIO ---- */

static int c6_sdr_probe(struct sdio_func *func, const struct sdio_device_id *id)
{
	struct c6_sdr *s;
	int err = -ENOMEM;

	if (func->num != 1)
		return -ENODEV;
	s = kzalloc(sizeof(*s), GFP_KERNEL);
	if (!s)
		return -ENOMEM;
	kref_init(&s->ref);
	mutex_init(&s->ctl);
	mutex_init(&s->reading);
	init_waitqueue_head(&s->wait);
	s->link.func = func;
	s->link.token = get_random_u32();
	s->link.buf = kmalloc(C6SDR_FRAME_BYTES, GFP_KERNEL);
	s->ring = vmalloc(RING_FRAMES * C6SDR_FRAME_BYTES);
	if (!s->link.buf || !s->ring)
		goto put;

	sdio_claim_host(func);
	err = sdio_enable_func(func);
	if (!err) {
		err = sdio_set_block_size(func, C6SDR_SDIO_BLOCK);
		if (err)
			sdio_disable_func(func);
	}
	sdio_release_host(func);
	if (err)
		goto put;

	sdio_set_drvdata(func, s);
	s->misc.minor = MISC_DYNAMIC_MINOR;
	s->misc.name = "c6_sdr0";
	s->misc.fops = &c6_sdr_fops;
	s->misc.mode = 0444;
	s->misc.parent = &func->dev;
	s->misc.groups = c6_sdr_groups;
	err = misc_register(&s->misc);
	if (err)
		goto disable;
	dev_info(&func->dev, "ESP32-C6 radio on /dev/c6_sdr0, %u Hz, %u bit\n", func->card->host->ios.clock, 1U << func->card->host->ios.bus_width);
	return 0;

disable:
	sdio_claim_host(func);
	sdio_disable_func(func);
	sdio_release_host(func);
put:
	kref_put(&s->ref, c6_sdr_free);
	return err;
}

static void c6_sdr_remove(struct sdio_func *func)
{
	struct c6_sdr *s = sdio_get_drvdata(func);

	misc_deregister(&s->misc);	/* no new open and no sysfs access after this */
	mutex_lock(&s->ctl);
	c6_sdr_stop(s);
	WRITE_ONCE(s->gone, true);
	mutex_unlock(&s->ctl);
	wake_up_interruptible(&s->wait);
	sdio_claim_host(func);
	sdio_disable_func(func);
	sdio_release_host(func);
	kref_put(&s->ref, c6_sdr_free);
}

static const struct sdio_device_id c6_sdr_ids[] = {
	{ SDIO_DEVICE(C6SDR_SDIO_VENDOR, C6SDR_SDIO_DEVICE) },
	{ }
};
MODULE_DEVICE_TABLE(sdio, c6_sdr_ids);

static struct sdio_driver c6_sdr_driver = {
	.name = "c6_sdio_sdr",
	.id_table = c6_sdr_ids,
	.probe = c6_sdr_probe,
	.remove = c6_sdr_remove,
};
module_sdio_driver(c6_sdr_driver);

MODULE_AUTHOR("Keven Crick");
MODULE_DESCRIPTION("ESP32-C6 receive-only radio over SDIO");
MODULE_LICENSE("GPL");
