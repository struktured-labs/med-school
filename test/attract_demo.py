"""Attract demo regression: the scripted CPU-vs-CPU attract round must play
end to end without desyncing (same start, checkpoints, final boards, and
return to title). Held DOWN carries into the next capsule in the demo too;
this recording still matches after that gate was removed.

  .venv/bin/python test/attract_demo.py
"""
import hashlib, sys
sys.path[:0] = ["test", "ref"]
from emu import Rom

def bhash(b):
    return hashlib.md5(bytes(b)).hexdigest()[:16]

# Re-recorded Dec 2026 on grok/nes-order (tools/mkdemo.py, seed 5219): the old input stream
# desynced once st_fall switched to the NES frame order (gravity, lateral, rotation).
START_FRAME = 1025
ROUND_FRAMES = 7072          # frames after demo start until mstate != 0
BACK_TITLE_FRAME = 8299     # absolute frame (from boot) when mode returns to title
# (tag, abs_frame, p1 board hash, p2 board hash, p1_board_nz, pidx)
CHECKPOINTS = [
    ('demo_start', 1025, 'f09f35a563783945', 'f09f35a563783945', 0, 0),
    ('t+60', 1085, 'c2c3b72e80c88cb5', 'c2c3b72e80c88cb5', 22, 3),
    ('t+120', 1145, 'a4d5d23e0fdb071f', 'a4d5d23e0fdb071f', 24, 4),
    ('t+180', 1205, '64577b83c40b62c7', '64577b83c40b62c7', 26, 5),
    ('t+240', 1265, 'ffede6ca4be743ba', 'ffede6ca4be743ba', 30, 6),
    ('t+300', 1325, 'dbbd96d7f031f880', 'dbbd96d7f031f880', 32, 8),
    ('t+360', 1385, '1140d120f6387050', '1140d120f6387050', 34, 9),
    ('t+420', 1445, 'b2d11adbd46efe0d', 'b2d11adbd46efe0d', 36, 10),
    ('t+480', 1505, '642164bcf0bc5ee3', '642164bcf0bc5ee3', 34, 10),
    ('t+540', 1565, '62d340cb6fba75c7', '62d340cb6fba75c7', 30, 10),
    ('t+600', 1625, '4142d64e04c24b9c', '4142d64e04c24b9c', 26, 10),
    ('t+660', 1685, '567bd3009626d5e8', '567bd3009626d5e8', 26, 10),
    ('t+720', 1745, '619d1a9e53967eec', '619d1a9e53967eec', 26, 10),
    ('t+780', 1805, '5d445b98c97202ca', '3c468215c2ab85d0', 29, 10),
    ('t+840', 1865, 'acbfb62312d90ab9', '23b543aba91d4a8a', 29, 10),
    ('t+900', 1925, '55daf668556ea903', '6fba174e8ef2cae5', 29, 10),
    ('t+960', 1985, 'fde0c1ac18300ba6', '88186e16abf42c2c', 29, 11),
    ('t+1020', 2045, 'fcbfbd9cc09e1542', '10a237e90cf72b04', 33, 13),
    ('t+1080', 2105, '99d01ddb17710605', '4babc28112cff69c', 35, 14),
    ('t+1140', 2165, 'e02d9a42753d2fee', 'e2c828c284ec4b6d', 37, 15),
    ('t+1200', 2225, '4432aef782b77e35', '386d5df6be035604', 39, 16),
    ('t+1260', 2285, 'e7b5f1795fe9a406', 'ba5292d340c72b07', 41, 17),
    ('t+1320', 2345, '6eeb745cb6113f34', '8cb9a27b0690f6a0', 43, 18),
    ('t+1380', 2405, '546209bb018b98d2', '80da64829fed52fa', 47, 20),
    ('t+1440', 2465, '9602b7c4d6bd3b21', '0e186ffd2df103f9', 45, 20),
    ('t+1500', 2525, '12502e812d42b0f5', '6c8ec4b8d0362af9', 41, 20),
    ('t+1560', 2585, '8e16438433b841da', 'c31ef7e26664e61d', 43, 20),
    ('t+1620', 2645, '96237a387b5c18a7', '624af294da6e8d7d', 43, 20),
    ('t+1680', 2705, '2b0ec4deaa9b7aa7', '7ab624b9d00b5f13', 43, 20),
    ('t+1740', 2765, 'f4d0bc8105b1c538', '9a9a69c9ff4f2ed1', 43, 20),
    ('t+1800', 2825, 'b3dfa8aefed30f58', '5bc22c2b71a3d1fc', 39, 20),
    ('t+1860', 2885, '85b3f17e34164620', '57b0c718f046acf7', 39, 21),
    ('t+1920', 2945, '2930003a26a4130b', '57b0c718f046acf7', 41, 22),
    ('t+1980', 3005, 'bfbf2140ca18df85', '66da4f45ed59b825', 43, 23),
    ('t+2040', 3065, '1c07fa37212675b2', '2754018766d3d1ec', 45, 24),
    ('t+2100', 3125, '8c1639151f09fd5e', 'f0548b43691208c0', 49, 26),
    ('t+2160', 3185, '4d93ae59d0aaae75', 'b981c6769a3c757a', 53, 28),
    ('t+2220', 3245, '48c54db1c1115558', 'ab8652e780d9c57f', 55, 29),
    ('t+2280', 3305, '7845c011f634ca37', '1bea3734ff342c03', 57, 30),
    ('t+2340', 3365, '8b8c98706a6a9e99', '2c92977e6e1b58cc', 59, 31),
    ('t+2400', 3425, '1fc718d2b37d76f8', 'a5a1e7a730d40c35', 63, 31),
    ('t+2460', 3485, '4cdaef2214c0a885', '9b737038bef177c5', 59, 31),
    ('t+2520', 3545, '815c94d1620f351c', 'e81a07e09698d333', 61, 33),
    ('t+2580', 3605, '589d9f9cb5a307f3', '1bef3e87c6d2b732', 65, 35),
    ('t+2640', 3665, '4e029102f22efc28', 'b6601e5f08bded78', 63, 35),
    ('t+2700', 3725, 'e4cb2516322d75b6', 'b6601e5f08bded78', 63, 35),
    ('t+2760', 3785, '1a90e74ab3f8196b', 'd40769da01947e33', 63, 35),
    ('t+2820', 3845, '41776942f3301950', 'fbc84ccdff6dacc8', 63, 36),
    ('t+2880', 3905, '41776942f3301950', '4935ee76ee28140b', 63, 36),
    ('t+2940', 3965, '41776942f3301950', 'b34bd7b6f954edd7', 63, 36),
    ('t+3000', 4025, '8b08ba7faa7378b9', 'c01f95c6543b4ece', 65, 37),
    ('t+3060', 4085, '19277ad088425b91', 'd27c95eb0f76b50e', 63, 37),
    ('t+3120', 4145, '05d54632c39d3fe3', 'efd2f8e59a625c28', 65, 37),
    ('t+3180', 4205, 'cecf8802f0bcb216', 'a4c076fcbf47b094', 65, 37),
    ('t+3240', 4265, '9d85d8c0ec4a21a7', 'a43ab3314de10557', 65, 37),
    ('t+3300', 4325, '9d85d8c0ec4a21a7', '08b9abe1aa2d1723', 65, 38),
    ('t+3360', 4385, '9d85d8c0ec4a21a7', '2fb10ad0263769b8', 65, 38),
    ('t+3420', 4445, '1ada0664d208f006', '7accf3d2f545633c', 67, 39),
    ('t+3480', 4505, '1ada0664d208f006', 'b2cedff1f92530dd', 67, 39),
    ('t+3540', 4565, '3aae074cadf37238', '572df322f9180830', 69, 40),
    ('t+3600', 4625, '0eba9b3872f9fa77', 'ffa01fd1d8a8d628', 71, 41),
    ('t+3660', 4685, '41b72f3dfb96cbb9', 'f80eea5f55dfd04e', 69, 41),
    ('t+3720', 4745, '09ca8d7072528721', 'a2ac513c2907eefa', 69, 41),
    ('t+3780', 4805, '8e013c79d6cb923d', 'd40a79604129b1f7', 71, 41),
    ('t+3840', 4865, '47c875bd683ae676', '5b6cf4bd6fd61ed1', 71, 42),
    ('t+3900', 4925, '60ae008be659aa76', '7a5f620d1efc385c', 73, 43),
    ('t+3960', 4985, 'f08ef62621e85810', '50aa5b3dd87dd0b0', 75, 44),
    ('t+4020', 5045, '2772f288fa492cbc', '74adc5a422493889', 77, 45),
    ('t+4080', 5105, '71539d8e4f3c9c9c', '4f418a8857328281', 77, 46),
    ('t+4140', 5165, '30ca5d1de5589247', '4558c1781e8b7245', 77, 46),
    ('t+4200', 5225, '06305de45821fa26', '4558c1781e8b7245', 78, 46),
    ('t+4260', 5285, 'ad2acf39ea4380ec', '0ac1ec0cb8383d0e', 78, 47),
    ('t+4320', 5345, '6814570c3c1260ff', '171d5ece3374dbe2', 76, 47),
    ('t+4380', 5405, 'e23310dc0d102841', '7656c7c966826bfe', 72, 47),
    ('t+4440', 5465, '8128a4d45c8c35dc', '43d5c1acc7a8f7a7', 72, 47),
    ('t+4500', 5525, '8128a4d45c8c35dc', '823ba14967c4d80e', 72, 48),
    ('t+4560', 5585, '5a039d77e164c000', 'e5c61c1f237ce37a', 76, 50),
    ('t+4620', 5645, '34f9db3b705102ba', '139dcd606f0b710e', 80, 51),
    ('t+4680', 5705, '726cf6febee2f9fd', '836ae0c8b6ab26bd', 78, 52),
    ('t+4740', 5765, '05ddec42e3ca589d', '40570fb845af1267', 78, 52),
    ('t+4800', 5825, '4eaa96df65c06b05', '54dabb154a935f9a', 74, 53),
    ('t+4860', 5885, 'e00f4b3421de7fd4', '6a33d97a56fa14f3', 72, 53),
    ('t+4920', 5945, '0c93942cfa00cede', '4528b1c17660302f', 72, 53),
    ('t+4980', 6005, 'cb478104f19410a3', '33253e7a8297a2f3', 67, 53),
    ('t+5040', 6065, '49e2c15be2311da9', 'ae101712fed2e465', 61, 53),
    ('t+5100', 6125, 'fa37ace9d6b44ae2', 'c955ca18dc42d956', 61, 53),
    ('t+5160', 6185, '65015fee354697b8', '97342f69ce9a2791', 61, 54),
    ('t+5220', 6245, '7e0dae76403e7be6', 'ad4a7f2d686cb109', 64, 54),
    ('t+5280', 6305, '7e0dae76403e7be6', '9fab8db582b520b2', 64, 55),
    ('t+5340', 6365, '3ddfce981c6d99a3', 'c4374bbd377986a0', 68, 57),
    ('t+5400', 6425, '2584fccf4063f19a', '6aed0d9d748bda26', 70, 58),
    ('t+5460', 6485, 'f738c7c8d0286b60', '542e0b4b3173e7e2', 67, 59),
    ('t+5520', 6545, 'b0f4d97c7933c2ea', '9d67449265a6660a', 67, 59),
    ('t+5580', 6605, '8929db7cbc250421', '481b46d74131845e', 67, 59),
    ('t+5640', 6665, '58fa1e20c33c093e', 'e11866796f51dd92', 63, 59),
    ('t+5700', 6725, 'f0f9f530649653ee', 'e81a27a7db750539', 63, 59),
    ('t+5760', 6785, '231ab370423c8625', '08be4a33818720bf', 63, 59),
    ('t+5820', 6845, 'b9c84af5d6c5a388', '3062246ac93da787', 63, 60),
    ('t+5880', 6905, 'bbb69a4087ae88a5', '393e692715b6f534', 61, 60),
    ('t+5940', 6965, '17f4e395ae536761', 'e39e0669ba020946', 61, 60),
    ('t+6000', 7025, '39ef79e599bfdfeb', '1d28e13e6eb610d6', 57, 60),
    ('t+6060', 7085, '9f5dcb4a40d08c7a', 'b23ffeaf4a4bbe54', 59, 62),
    ('t+6120', 7145, '9f5dcb4a40d08c7a', '2067b63b4052497c', 59, 62),
    ('t+6180', 7205, 'debfb67e3ccf967a', '21f722b80cc2d1ba', 63, 64),
    ('t+6240', 7265, '329607dba6e77756', 'cb55ed99ec91135c', 67, 65),
    ('t+6300', 7325, '118772c7a6e08cb3', 'f56a05e1306d1c18', 69, 67),
    ('t+6360', 7385, 'f1d7fe3380a38606', '759184aa6f91102c', 69, 68),
    ('t+6420', 7445, '2e34c0b147599ac6', '90b631e528eca048', 69, 68),
    ('t+6480', 7505, 'e95001057f369de3', 'c08573c65859d1e4', 69, 68),
    ('t+6540', 7565, '451ead9e84979b67', '29c55f795c8cca95', 61, 68),
    ('t+6600', 7625, 'e0f162b52d36be44', '70e91e5874bd44d1', 61, 68),
    ('t+6660', 7685, '6348e3962266725a', 'a5300e2531e52768', 61, 68),
    ('t+6720', 7745, '6de2f027fcf86de9', 'e7d40be3693233bb', 61, 68),
    ('t+6780', 7805, '68ed5f3f41076389', '692f95a5078af569', 61, 68),
    ('t+6840', 7865, '1c8258f43ab1410c', 'cbaf8c7f472da3ff', 62, 69),
    ('t+6900', 7925, 'dd92f2d67566288e', '12d8c86929445110', 64, 70),
    ('t+6960', 7985, 'e0ef33d1b2bac14d', 'c4fe8e5d3b467646', 68, 71),
    ('t+7020', 8045, '04ee937ef0969ecc', '1492fef45089b7ed', 70, 73),
    ('round_over', 8097, '28fba61209bfd203', '011dbf08aeb64045', 68, 73),
    ('back_title', 8299, '28fba61209bfd203', '011dbf08aeb64045', 68, 73),
]
FINAL = ('28fba61209bfd203', '011dbf08aeb64045')

def main():
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.step(0, 5)
    r.w(r.L["copro_ok"], 0)
    checks = []
    def check(name, ok, info=""):
        checks.append(ok)
        print(("PASS" if ok else "FAIL") + f"  {name} {info}")

    started = None
    for f in range(2000):
        r.step(0)
        if r.r("demo"):
            started = f
            break
    check("demo starts", started is not None, f"frame={started}")
    # cynes leaves some power-on state (open bus) unset, so the title can reach the demo one frame
    # early or late from boot; everything after the demo starts is checked relative to that frame.
    check("demo starts on the recorded frame (+-1 power-on jitter)", started is not None and abs(started - START_FRAME) <= 1,
          f"got {started} want {START_FRAME}")
    shift = started - START_FRAME
    want = {rec[1] + shift: rec for rec in CHECKPOINTS}
    ended = None
    titled = None
    for f in range(1, 25000):
        r.step(0)
        absf = started + f
        if r.r("mstate") != 0 and ended is None:
            ended = f
        if ended is not None and r.r("mode") == 0 and r.r("demo") == 0 and titled is None:
            titled = absf
        if absf in want:
            tag, _, h, h2, nz, pidx = want[absf]
            p1 = r.ram(0x400, 128)
            p2 = r.ram(0x500, 128)
            got = bhash(p1)
            check(f"{tag} board", got == h and bhash(p2) == h2,
                  f"hash={got} nz={sum(1 for x in p1 if x)} pidx={r.r('pidx')}")
            check(f"{tag} nz/pidx", sum(1 for x in p1 if x) == nz and r.r("pidx") == pidx,
                  f"nz={sum(1 for x in p1 if x)} pidx={r.r('pidx')}")
        if titled is not None:
            break
        if ended is not None and f - ended > 800:
            break

    check("round ends on the recorded frame (no early top-out / stuck demo)",
          ended == ROUND_FRAMES, f"got {ended} want {ROUND_FRAMES}")
    check("returns to the title",
          titled == BACK_TITLE_FRAME + shift, f"got {titled} want {BACK_TITLE_FRAME + shift}")
    check("final boards match the recording",
          (bhash(r.ram(0x400, 128)), bhash(r.ram(0x500, 128))) == FINAL,
          f"p1={bhash(r.ram(0x400, 128))} p2={bhash(r.ram(0x500, 128))}")

    ok = all(checks)
    print(f"{sum(checks)}/{len(checks)} attract-demo checks passed" if ok else "ATTRACT DEMO CHECKS FAILED")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
