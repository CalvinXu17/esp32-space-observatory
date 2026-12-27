# Security and radio safety

## Never transmit
This project receives. **Do not add, flash or send anything here that transmits outside the bands and limits your country allows for the device.** The frequencies this receiver tunes to belong to licensed cellular, satellite and navigation services. A cheap chip can disturb them, and emergency calls run over them.

- Pull requests with transmit code, backscatter, jamming, replay or decryption are closed without discussion.
- `firmware/README.md` explains the interlock, how to audit an image, and its limit: the vendor's radio library makes a few short calibration tones at boot.
- If `TXAUDIT` ever shows `after_boot_blocked` above 0, unplug the board and report it.

## What may be received
The decoders read public broadcast messages that networks send to every phone: synchronisation, system information. They do not read calls, messages, data or identities of people, and contributions that would are not accepted. Receiving, and publishing what you received, is regulated differently in every country. Check your rules.

## Your privacy
- **Raw recordings and logs show where you live.** So do screenshots of the page with its coordinates, lists of cells, and Doppler tables. Keep `data/`, `.env` and `config.json` private; git ignores them.
- The page listens on 127.0.0.1 and has no login. `--host 0.0.0.0` opens it to your local network: do that only where you trust everybody. Do not put it on the internet.
- `ALLOW_WEB_ORIGIN` and `--allow-listentospace` let one other web page read this station in your browser, its exact place included. Off by default. That page can only read; orders are refused from every page but the receiver's own.
- Reporting to a network is off by default. `collector/README.md` lists what is sent.
- Before you publish a fork: `python3 scripts/privacy_audit.py --words FILE`, with your own list of words kept **outside** the repository.

## Reporting a problem
Use the private vulnerability report of the hosting platform. Please do not attach raw recordings.
