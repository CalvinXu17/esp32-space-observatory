ASSERT(_iram_end <= 0x40820000, "code overlaps the sample ring")
ASSERT(_data_end <= 0x40820000, "data overlap the sample ring")
ASSERT(_bss_end <= 0x40820000, "zeroed data overlap the sample ring")
