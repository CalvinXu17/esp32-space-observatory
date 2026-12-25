"""sib1head.py: the identity part of SIB1 (TS 38.331), read bit by bit after the UPER rules; no ASN.1 library. Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only"""
def parse(hx):
    b = "".join(format(x, "08b") for x in bytes.fromhex(hx)); at = 0
    def u(n):
        nonlocal at; v = int(b[at:at + n], 2); at += n; return v
    assert u(1) == 0 and u(1) == 1, "not SystemInformationBlockType1"
    names = ["cellSelectionInfo", "connEstFailureControl", "si_SchedulingInfo", "servingCellConfigCommon", "ims_EmergencySupport", "eCallOverIMS_Support", "ue_TimersAndConstants", "uac_BarringInfo", "useFullResumeID", "lateNonCriticalExtension", "nonCriticalExtension"]; have = {n: bool(u(1)) for n in names}; o = dict(present=[n for n in names if have[n]])
    if have["cellSelectionInfo"]:
        f = [u(1) for _ in range(4)]; o["q_RxLevMin_dBm"] = 2 * (u(6) - 70)
        if f[0]: o["q_RxLevMinOffset"] = u(3) + 1
        if f[1]: o["q_RxLevMinSUL_dBm"] = 2 * (u(6) - 70)
        if f[2]: o["q_QualMin_dB"] = u(5) - 43
        if f[3]: o["q_QualMinOffset"] = u(3) + 1
    ext, res = u(1), u(1); o["cells"] = []; mcc = None
    for _ in range(u(4) + 1):
        x, tac, ran = u(1), u(1), u(1); c = dict(plmn=[])
        for _ in range(u(4) + 1):
            if u(1): mcc = "".join(str(u(4)) for _ in range(3))
            n = 2 + u(1); c["plmn"].append(mcc + "-" + "".join(str(u(4)) for _ in range(n)))
        c["trackingAreaCode"] = u(24) if tac else None; c["ranac"] = u(8) if ran else None; c["cellIdentity"] = u(36); c["cellReservedForOperatorUse"] = u(1) == 0
        assert not x, "extension not read"; o["cells"].append(c)
    o["bits_read"] = at; return o
if __name__ == "__main__":
    import sys, json; print(json.dumps(parse(sys.argv[1]), indent=1))
