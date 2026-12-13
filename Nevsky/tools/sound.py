"""Generate original onboard and exterior sound effects, including 3 engines.

Run with Python, numpy, scipy and ffmpeg. No recordings or samples required.
Regenerate the optional Russian PA clips separately with sound_pa.py.
"""
from pathlib import Path
import subprocess
import numpy as np
from scipy import signal

HZ = 32000
AUDIO = Path(__file__).resolve().parents[1] / "game" / "audio"
rng = np.random.default_rng(2164298)
TAU = np.pi * 2


def time(seconds):
    return np.arange(round(seconds * HZ)) / HZ


def normalize(x):
    return x / max(np.sqrt((x * x).mean()), 1e-8)


def band(x, lo, hi, wrap=True):
    sos = signal.butter(2, (lo, hi), btype="bandpass", fs=HZ, output="sos")
    pad = min(HZ // 2, len(x)) if wrap else 0
    if pad:
        x = np.concatenate((x[-pad:], x))
    y = signal.sosfilt(sos, x)
    return normalize(y[pad:])


def noise(t, lo, hi):
    return band(rng.normal(size=len(t)), lo, hi)


def sin(t, f):
    return np.sin(TAU * f * t)


def envelope(t, start=0, attack=.005, decay=.1, sustain=0):
    a = np.maximum(0., t - start)
    return np.minimum(a / attack, 1) * np.exp(-np.maximum(0., a - sustain) / decay)


def room(x, t60=.45, send=.18):
    """Short early reflections and a band-limited diffuse tail."""
    t = time(t60)
    ir = rng.normal(size=t.size) * envelope(t, .018, .035, t60 / 6.9)
    ir /= max(np.linalg.norm(ir), 1e-9)
    ir[round(HZ * .022)] += .76
    ir[round(HZ * .041)] -= .44
    filtered = signal.sosfilt(signal.butter(1, (95, 4900), fs=HZ, btype="bandpass", output="sos"), x)
    return x + send * signal.oaconvolve(filtered, ir)[:len(x)]


def save(name, x, loop=False):
    x = x - x.mean(axis=0)
    if not loop:
        x[:30] *= np.linspace(0, 1, 30)
        x[-480:] *= np.linspace(1, 0, 480)
    x = x / max(abs(x).max(), 1e-8) * .855
    if not np.all(np.isfinite(x)):
        raise ValueError(f"{name} contains invalid samples")
    AUDIO.mkdir(exist_ok=True, parents=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(HZ),
                    "-ac", str(x.ndim), "-i", "-", "-c:a", "libvorbis", "-q:a", "4",
                    str(AUDIO / f"{name}.ogg")], input=x.astype("<f4").tobytes(), check=True)
    print(f"{name:14s} {len(x)/HZ:5.2f}s peak –1.4 dB, rms {20*np.log10(x.std()):5.1f} dB")


def engine(model, load):
    """One loop per operating point. Each hit follows a 4-stroke cycle at the
    nominal RPM. Exhaust pressure, valve train and intake are layered separately.
    Exact cycle counts and circular convolution keep the seams continuous.
    """
    cyl = (4, 6, 6)[model]
    rpm = (720, 660, 600)[model] if not load else (1800, 1680, 1560)[model]
    t = time(4)
    fires = round(rpm / 120 * cyl * 4)
    angle = np.arange(fires) / fires
    balance = rng.uniform(.86, 1.14, size=cyl)
    jitter = (.00044 if load else .0012) * (
        1.5 * sin(angle, 3) + sin(angle, 7) + .65 * sin(angle, 14)
        + rng.uniform(-.45, .45, size=fires))
    firing = np.rint((angle * 4 + jitter) * HZ).astype(int) % len(t)
    impulse = np.zeros_like(t)
    impulse[firing] += rng.uniform(.86, 1.13, size=fires) * balance[np.arange(fires) % cyl]
    def ring(seconds, frequency, decay, sweep):
        hit = np.maximum(t - seconds, 0.)
        resonator = np.sin(TAU * (frequency * hit + sweep * (1.-np.exp(-hit*410)))) * np.exp(-hit / decay)
        return normalize(np.fft.irfft(np.fft.rfft(impulse) * np.fft.rfft(resonator)))

    bass = (120, 106, 91)[model]
    chamber = ring(.0002, bass, .008, .29) + .66 * ring(.002, bass * .71, .015, .07)
    exhaust = ring(.0045, bass*2.15, .0052, .08) + .58*ring(.006, 325, .0027, .12)
    valves = ring(.0038, 765, .002, .44) + .6*ring(.006, 1300, .0019, .19)
    clatter = (noise(t, 480, 3400) + .47 * noise(t, 3400, 6300)) * (.63 * abs(valves) + .49)
    intake = noise(t, 140, 540) * (.55 + .3*abs(exhaust))
    lower = np.tanh(.51 * chamber + .32 * exhaust)
    resonance = band(lower, 54, 185)
    x = (1.35 * lower + .57 * resonance + (.095 if load else .066) * valves
         + (.117 if model == 2 else .072) * clatter + (.25 if load else .135) * intake)
    x += .071 * noise(t, 740, 1840) + .085 * noise(t, 46, 187)
    x = .8 * x + .21 * np.roll(x, 184) - .11 * np.roll(x, 353)
    save(f"{'load' if load else 'idle'}{model}", band(np.tanh(x * .75), 33, 7000), True)


def road_and_rain():
    t = time(7.5)
    tread = np.sin(TAU * (457 * t / 7.5 + .32 * sin(t / 7.5, 24)))
    rolling = noise(t, 64, 188) * (.94 + .12 * tread) + .79 * noise(t, 255, 970)
    rolling += .33 * noise(t, 1430, 5250) + .27 * noise(t, 38, 76)
    save("road", rolling * (1 + .057*sin(t/7.5, 7)), True)
    t = time(5.)
    spool = sin(t, 867) + .32 * sin(t, 1734) + .14 * sin(t, 2601)
    save("turbo", .45 * spool + noise(t, 870, 965) + 1.29 * noise(t, 780, 3870), True)

    def drops():
        t = time(13.75)
        x = np.zeros_like(t)
        for _ in range(1800):
            p = rng.integers(0, len(t))
            f = rng.uniform(270., 3900.)
            a = rng.uniform(.02, .44)**2
            d = time(.049)
            droplet = np.sin(TAU * f * d * (1.04 + 5.2 * d)) + rng.normal(size=len(d)) * .39
            x[(p + np.arange(len(d))) % len(t)] += droplet * a * envelope(d, 0, .00045, .0056)
        rain = .27*noise(t, 150, 305) + .75 * noise(t, 500, 2470) + .67 * noise(t, 2400, 9200)
        return (rain + .063 * normalize(x)) * (.93 + .056*sin(t/13.75, 4))
    save("rain", np.column_stack((drops(), drops())), True)


def street():
    t = time(24.)
    field = np.zeros((len(t), 2))
    field[:, 0] = .41 * noise(t, 54, 295) + .11 * noise(t, 200, 1250)
    field[:, 1] = .41 * noise(t, 54, 295) + .11 * noise(t, 200, 1250)
    # Distant cars on both sides, with propagation delay, Doppler shift and
    # tire hiss. Start and end samples meet with the same envelopes.
    for i in range(11):
        speed = rng.uniform(7, 17) * rng.choice([-1, 1])
        road_offset = rng.uniform(7, 29)
        x = speed * ((t + rng.uniform(0, 24)) % 24 - 12)
        r = np.hypot(x, road_offset)
        f = rng.integers(52, 97)
        tau = t - r / 343
        motor = .25 * sin(tau, f) + .14 * sin(tau, f*2) + .12 * sin(tau, f*3)
        tyres = noise(t, 500, 4900) * .53 + noise(t, 270, 840) * .52
        level = np.clip((11 - np.abs(x/speed))*.2, 0., 1.) * 10 / r
        for c in range(2):
            field[:, c] += (motor + tyres) * level * (.82 + .28*(2*c-1)*x/r)
    save("city", field, True)


def auxiliaries():
    # One wiper half-stroke. Blades slow at each end and rubber flips over
    # at reversal. The animation uses angular phase 3.95 rad/s.
    t = time(np.pi / 3.95)
    speed = np.maximum(0, np.sin(3.95*t))
    swish = noise(t, 230, 640) + .47 * noise(t, 1150, 3330)
    motor = sin(t, 138) + .34 * sin(t, 276)
    x = (swish + .19 * motor) * speed**.79
    x += .81 * noise(t, 120, 310) * envelope(t, .01, .003, .042)
    x += .42 * noise(t, 790, 2110) * envelope(t, .014, .001, .021)
    x += .32 * sin(t / (1 + 3.1*t), 701) * envelope(t, .018, .003, .04)
    save("wiper", room(x, .18, .12))

    # Transmission output shaft under retarder load. Rounded line spectra,
    # fluid noise, gear-mesh sidebands and the lower axle bearing rumble.
    t = time(4)
    phase = TAU * 448 * t + .13 * sin(t, 18)
    rotor = np.sin(phase) + .54 * np.sin(phase * 2) + .24 * np.sin(phase * 3)
    x = .86 * rotor + .5 * noise(t, 413, 471) + .51 * noise(t, 740, 1280)
    x += .77 * noise(t, 206, 612) + .32 * noise(t, 68, 127)
    save("retarder", x, True)


def doors_and_brakes():
    for opening in [True, False]:
        t = time(1.42)
        air = noise(t, 1130, 5340) + .67 * noise(t, 560, 870)
        x = air * envelope(t, .035, .024, .17)
        x += .22 * noise(t, 235, 1130) * envelope(t, .09, .12, .08, .55)
        x += .12 * sin(t+.08*t*t, 427 if opening else 409) * envelope(t, .175, .1, .075, .5)
        for start, weight in [(.008, .86), (.064, .67), (.742, 1.36), (.783, 2.42 if not opening else 1.45)]:
            k = noise(t, 1040, 2180) * envelope(t, start, .001, .009)
            k += (noise(t, 90, 271) + .44 * sin(t, 103)) * envelope(t, start, .002, .051)
            x += weight * k
        if not opening:
            x += 1.24 * sin(t, 987) * (envelope(t, .02, .014, .014, .092)
                                         + envelope(t, .195, .014, .014, .092))
        save("open" if opening else "close", room(x))
    t = time(1.55)
    spray = (noise(t, 720, 1370) * .71 + noise(t, 2160, 8190)) * envelope(t, .01, .023, .16)
    spray += .72 * noise(t, 810, 4310) * envelope(t, .218, .008, .19)
    spray += .42 * sin(t/(1+.38*t), 1274) * envelope(t, .094, .061, .104)
    save("valve", room(spray))
    t = time(.95)
    clank = noise(t, 100, 410) * envelope(t, 0, .003, .095)
    clank += .39 * noise(t, 620, 4800) * envelope(t, 0, .002, .03)
    clank += .98 * noise(t, 55, 121) * envelope(t, .008, .009, .12)
    clank += .44 * noise(t, 270, 2850) * envelope(t, .075, .001, .055)
    save("impact", room(clank))


def signals():
    t = time(1.69)
    chime = np.zeros_like(t)
    for hz, start in [(830.61, 0), (622.25, .254)]:
        tone = sin(t, hz) + .20 * sin(t, hz*2.013) + .073 * sin(t, hz*3.65)
        chime += tone * envelope(t, start, .009, .229)
    save("bell", room(chime, .64, .21))
    t = time(.46)
    save("reverse", room((sin(t, 1045) + .12 * sin(t, 2090)) * envelope(t, 0, .009, .013, .225)))
    t = time(.145)
    tick = .54*noise(t, 1450, 4270) * envelope(t, 0, .0008, .009)
    tick += (noise(t, 410, 745) + .4 * sin(t, 742)) * envelope(t, .004, .0009, .012)
    save("tick", room(tick, .2, .19))
    t = time(1.13)
    horns = np.zeros_like(t)
    for f, start in [(335.5, .012), (425.3, .04)]:
        a = np.maximum(t-start, 0)
        p = TAU * f * (a + .0033*np.exp(-a/.033)) + .05*sin(t, 4.8)
        wave = np.tanh(2.0*np.sin(p) + .72*np.sin(2*p+.31))
        env = envelope(a, 0, .048, .032, .398)
        horns += env * (wave + .45*np.sin(3*p) + .25*np.sin(4*p) + .035*noise(t, 430, 2500))
    save("horn", room(horns, .85, .45))


if __name__ == "__main__":
    for idx in range(3):
        engine(idx, False)
        engine(idx, True)
    road_and_rain()
    street()
    doors_and_brakes()
    signals()
    rng = np.random.default_rng(21675)
    auxiliaries()
