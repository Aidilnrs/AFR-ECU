<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Simulator ECU CO2</title>
<!-- PyScript: menjalankan kode Python langsung di dalam HTML -->
<script type="module" src="https://cdn.jsdelivr.net/npm/@pyscript/core@0.6/dist/core.js"></script>
<style>
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#121417);--ink:light-dark(#16181b,#e8eaed);--mute:light-dark(#5f6670,#9aa1aa);--line:light-dark(#dde1e5,#2c3036);--box:light-dark(#f6f7f8,#1a1d21);--biru:#1f6feb;--oranye:#e8590c}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
.wrap{max-width:900px;margin:0 auto;padding:20px 16px 32px}
h1{font-size:26px;margin:0 0 4px}
h2{font-size:17px;margin:0 0 8px}
p.sub{margin:0 0 16px;color:var(--mute)}
table.data{width:100%;border-collapse:collapse;margin-bottom:16px}
table.data td{padding:7px 4px;border-bottom:1px solid var(--line)}
table.data td:last-child{text-align:right;font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}
.rpm{display:flex;align-items:center;gap:10px}
.rpm .bar{flex:1;height:10px;background:var(--box);border:1px solid var(--line);border-radius:5px;overflow:hidden}
.rpm .bar i{display:block;height:100%;width:0;background:var(--biru)}
.kontrol{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:16px}
button,input[type=number]{font:inherit;height:44px;border:1px solid var(--line);border-radius:8px;background:var(--box);color:var(--ink);padding:0 14px;cursor:pointer}
input[type=number]{width:5em;cursor:text}
button.aktif{background:var(--ink);color:var(--bg)}
.tombol-gas{width:56px;font-size:20px;touch-action:none;user-select:none;-webkit-user-select:none}
label{display:flex;gap:8px;align-items:center;min-height:44px}
input[type=range]{width:180px}
.kurva{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:16px}
.kurva svg{width:100%;height:auto;display:block;border:1px solid var(--line);border-radius:8px}
.kurva svg text{fill:var(--mute);font-size:12px;font-family:system-ui,sans-serif}
.status{font-weight:600}
.memuat{color:var(--mute)}
</style>
</head>
<body>
<div class="wrap">
  <h1>Simulator ECU autokoreksi CO2</h1>
  <p class="sub">Mesin bensin. Tahan ▲ untuk menarik gas, lepas agar throttle kembali sendiri. Tombol Tahan mengunci bukaan.</p>

  <div class="kontrol">
    <button class="tombol-gas" id="turun" aria-label="Tutup throttle">▼</button>
    <button class="tombol-gas" id="naik" aria-label="Tarik gas">▲</button>
    <button id="tahan">Tahan</button>
    <input type="number" id="nilai" min="0" max="100" value="30" aria-label="Bukaan throttle (%)">
    <button id="set">Tahan di %</button>
  </div>
  <div class="kontrol">
    <label><input type="checkbox" id="auto" checked> Autokoreksi CO2</label>
    <label><input type="checkbox" id="kthr" checked> Koreksi throttle</label>
    <label>Injektor <input type="range" id="inj" min="70" max="130" value="90"> <span id="injtxt">90 %</span></label>
  </div>

  <table class="data">
    <tr><td>Status ECU</td><td class="status" id="status"><span class="memuat">memuat Python…</span></td></tr>
    <tr><td>Throttle</td><td id="tps">0 %</td></tr>
    <tr><td colspan="2"><div class="rpm"><span>RPM</span><div class="bar"><i id="rpmbar"></i></div><strong id="rpm">0</strong></div></td></tr>
    <tr><td>CO2 teoritis</td><td id="co2t">-</td></tr>
    <tr><td>CO2 aktual (sensor)</td><td id="co2">-</td></tr>
    <tr><td>Selisih CO2</td><td id="selisih">-</td></tr>
    <tr><td>AFR aktual (teoritis 14,7)</td><td id="afr">-</td></tr>
    <tr><td>Lambda (λ)</td><td id="lam">-</td></tr>
    <tr><td>Udara masuk</td><td id="udara">-</td></tr>
    <tr><td>Bensin masuk</td><td id="bb">-</td></tr>
    <tr><td>Koreksi ECU</td><td id="faktor">-</td></tr>
  </table>

  <div class="kurva">
    <div><h2>Kurva teoritis CO2 terhadap λ</h2><svg id="g1" viewBox="0 0 400 240"></svg></div>
    <div><h2>CO2 aktual mengejar teoritis (15 detik)</h2><svg id="g2" viewBox="0 0 400 240"></svg></div>
  </div>
</div>

<script type="py">
# =============================================================
#  PROTOTIPE AUTOKOREKSI ECU BERBASIS CO2 (Python di dalam HTML)
#  Materi: operasi, array (list), if, fungsi
# =============================================================
import random
from pyscript import document, window
from pyodide.ffi import create_proxy

# ---------- Nilai teoritis bensin (CH1,87) ----------
AFR_TEORI = 14.7
Y_H = 1.87                 # atom H per atom C
A_O2 = 1 + Y_H / 4         # mol O2 per mol bahan bakar (stoikiometris)
DT = 0.05                  # 1 langkah simulasi = 0,05 detik


def co2_teoritis(lam):
    """% CO2 kering di gas buang untuk nilai lambda tertentu."""
    if lam >= 1:                                   # miskin: sisa O2
        return 100 / (1 + (lam - 1) * A_O2 + 3.76 * lam * A_O2)
    co = 2 * A_O2 * (1 - lam)                      # kaya: sebagian jadi CO
    if co > 1:
        co = 1
    return 100 * (1 - co) / (1 + 3.76 * lam * A_O2)


def lambda_dari_co2(co2, cabang):
    """Kebalikan kurva: dari CO2 sensor menaksir lambda."""
    f = co2 / 100
    if f <= 0:
        return 1.5
    if cabang == "miskin":
        return (1 / f - 1 + A_O2) / (4.76 * A_O2)
    return (1 - 2 * A_O2 - f) / (3.76 * A_O2 * f - 2 * A_O2)


CO2_TEORI = co2_teoritis(1.0)


def batas(x, bawah, atas):
    if x < bawah:
        return bawah
    if x > atas:
        return atas
    return x


# ---------- Data (state) ----------
mesin = {"tps": 0.0, "tps_lalu": 0.0, "tps_lalu_ecu": 0.0,"rpm": 800.0, "co2": CO2_TEORI, "lam": 1.0,
         "udara": 0.0, "bb": 0.0, "injektor": 0.90}
ecu = {"faktor": 1.0, "auto": True, "kthr": True, "cabang": "miskin", "langkah": 0.0,
       "co2_lalu": None, "hitung": 0, "jumlah": 0.0, "n": 0, "transien": 0, "status": ""}
tombol = {"naik": False, "turun": False, "tahan": False, "target": None}
riwayat_co2 = []           # array untuk grafik
riwayat_tps = []


# ---------- Throttle ----------
def gerak_throttle():
    tps = mesin["tps"]
    if tombol["target"] is not None:               # menuju bukaan yang diketik
        selisih = tombol["target"] - tps
        if abs(selisih) <= 5:
            tps = tombol["target"]
            tombol["target"] = None
        elif selisih > 0:
            tps = tps + 5
        else:
            tps = tps - 5
    elif tombol["naik"]:
        tps = tps + 2                              # 40 %/detik
    elif tombol["turun"]:
        tps = tps - 3
    elif not tombol["tahan"]:
        tps = tps - 8                              # pegas pengembali
    mesin["tps"] = batas(tps, 0, 100)


# ---------- Mesin ----------
def langkah_mesin(bb_perintah, perubahan_tps):
    rpm_target = 800 + 55 * mesin["tps"]
    mesin["rpm"] = mesin["rpm"] + (rpm_target - mesin["rpm"]) * 0.08
    mesin["udara"] = mesin["rpm"] / 1000 * (1 + 0.12 * mesin["tps"])   # g/s

    # bensin yang benar-benar sampai: ada galat injektor dan efek film di intake
    efek_film = 1 - 0.03 * perubahan_tps          # gas ditarik -> sebagian bensin menempel
    bb = bb_perintah * mesin["injektor"] * batas(efek_film, 0.5, 1.5)
    mesin["bb"] = bb

    if bb <= 0:
        mesin["lam"] = 9.9
    else:
        mesin["lam"] = mesin["udara"] / (bb * AFR_TEORI)

    # sensor CO2 lambat merespon + noise kecil
    target = co2_teoritis(batas(mesin["lam"], 0.6, 3.0))
    mesin["co2"] = mesin["co2"] + (target - mesin["co2"]) * 0.3 + random.uniform(-0.02, 0.02)


# ---------- ECU ----------
def koreksi_throttle(perubahan_tps):
    """Gas ditarik -> tambah bensin sesaat, gas dilepas -> kurangi."""
    if not ecu["kthr"]:
        return 1.0
    if perubahan_tps > 0.5 or perubahan_tps < -0.5:
        ecu["transien"] = 20                       # bekukan autokoreksi 1 detik
    return 1 + 0.028 * perubahan_tps


def autokoreksi():
    """Bandingkan CO2 sensor dengan teoritis lalu ubah faktor bensin."""
    if not ecu["auto"]:
        ecu["status"] = "Autokoreksi mati"
        return
    if ecu["transien"] > 0:
        ecu["transien"] = ecu["transien"] - 1
        ecu["hitung"], ecu["jumlah"], ecu["n"], ecu["co2_lalu"] = 0, 0.0, 0, None
        ecu["status"] = "Koreksi throttle (transien)"
        return

    ecu["hitung"] = ecu["hitung"] + 1
    if ecu["hitung"] <= 8:                         # tunggu gas buang sampai sensor
        return
    ecu["jumlah"] = ecu["jumlah"] + mesin["co2"]
    ecu["n"] = ecu["n"] + 1
    if ecu["n"] < 4:                               # rata-rata 4 bacaan
        return

    co2 = ecu["jumlah"] / ecu["n"]
    ecu["hitung"], ecu["jumlah"], ecu["n"] = 0, 0.0, 0

    # tentukan kaya/miskin dari hasil koreksi sebelumnya
    if ecu["co2_lalu"] is not None and ecu["langkah"] != 0:
        beda = co2 - ecu["co2_lalu"]
        if abs(beda) > 0.05:
            if beda * ecu["langkah"] > 0:
                ecu["cabang"] = "miskin"           # tambah bensin, CO2 naik
            else:
                ecu["cabang"] = "kaya"             # tambah bensin, CO2 turun
    ecu["co2_lalu"] = co2

    lam_taksir = lambda_dari_co2(co2, ecu["cabang"])
    langkah = 0.6 * (lam_taksir - 1)
    if CO2_TEORI - co2 < 0.1:
        langkah = 0.0
        ecu["status"] = "CO2 sudah mendekati teoritis"
    elif abs(langkah) < 0.004:
        langkah = 0.004                            # dorongan kecil untuk mengecek arah
        ecu["status"] = "Mengejar CO2 teoritis"
    else:
        ecu["status"] = "Mengejar CO2 teoritis (" + ecu["cabang"] + ")"
    faktor_baru = batas(ecu["faktor"] * (1 + langkah), 0.6, 1.5)
    ecu["langkah"] = faktor_baru / ecu["faktor"] - 1
    ecu["faktor"] = faktor_baru


def langkah_ecu():
    perubahan_tps = mesin["tps"] - mesin["tps_lalu"]
    mesin["tps_lalu"] = mesin["tps"]
    udara_terukur = mesin["udara"]                 # sensor udara (terlambat 1 langkah)
    if ecu["kthr"]:                                # prediksi udara dari bukaan throttle baru
        udara_terukur = udara_terukur * (1 + 0.12 * mesin["tps"]) / (1 + 0.12 * mesin["tps_lalu_ecu"])
    mesin["tps_lalu_ecu"] = mesin["tps"]
    bb_teori = udara_terukur / AFR_TEORI           # bensin teoritis
    bb = bb_teori * ecu["faktor"] * koreksi_throttle(perubahan_tps)
    autokoreksi()
    return bb, perubahan_tps


# ---------- Tampilan ----------
def angka(x, d):
    return f"{x:.{d}f}".replace(".", ",")


def isi(id_, teks):
    document.getElementById(id_).textContent = teks


def kurva_teoritis():
    w, h, kiri, bawah = 400, 240, 40, 30
    def X(l): return kiri + (l - 0.7) / 0.8 * (w - kiri - 10)
    def Y(c): return h - bawah - c / 16 * (h - bawah - 10)
    titik = []
    for i in range(81):
        l = 0.7 + i * 0.01
        titik.append(f"{X(l):.1f},{Y(co2_teoritis(l)):.1f}")
    s = ""
    for c in [0, 5, 10, 15]:
        s += f'<line x1="{kiri}" x2="{w-10}" y1="{Y(c):.1f}" y2="{Y(c):.1f}" stroke="currentColor" opacity=".12"/>'
        s += f'<text x="{kiri-6}" y="{Y(c)+4:.1f}" text-anchor="end">{c}%</text>'
    for l in [0.8, 1.0, 1.2, 1.4]:
        s += f'<text x="{X(l):.1f}" y="{h-10}" text-anchor="middle">λ {angka(l,1)}</text>'
    s += f'<line x1="{X(1):.1f}" x2="{X(1):.1f}" y1="10" y2="{h-bawah}" stroke="currentColor" opacity=".3" stroke-dasharray="4 4"/>'
    s += f'<polyline points="{" ".join(titik)}" fill="none" stroke="#1f6feb" stroke-width="2.5"/>'
    lam = batas(mesin["lam"], 0.7, 1.5)
    s += f'<circle cx="{X(lam):.1f}" cy="{Y(mesin["co2"]):.1f}" r="6" fill="#e8590c"/>'
    s += f'<text x="{w-12}" y="24" text-anchor="end"><tspan fill="#e8590c">●</tspan> titik mesin sekarang</text>'
    document.getElementById("g1").innerHTML = s


def kurva_riwayat():
    w, h, kiri, bawah = 400, 240, 40, 30
    n = len(riwayat_co2)
    def X(i): return kiri + i / 299 * (w - kiri - 10)
    def Y(c): return h - bawah - batas(c, 0, 16) / 16 * (h - bawah - 10)
    s = ""
    for c in [0, 5, 10, 15]:
        s += f'<line x1="{kiri}" x2="{w-10}" y1="{Y(c):.1f}" y2="{Y(c):.1f}" stroke="currentColor" opacity=".12"/>'
        s += f'<text x="{kiri-6}" y="{Y(c)+4:.1f}" text-anchor="end">{c}%</text>'
    s += f'<text x="{kiri}" y="{h-10}">-15 s</text><text x="{w-10}" y="{h-10}" text-anchor="end">sekarang</text>'
    if n > 1:
        awal = 300 - n
        tps = [f"{X(awal+i):.1f},{h-bawah-riwayat_tps[i]/100*(h-bawah-10):.1f}" for i in range(n)]
        s += f'<polyline points="{" ".join(tps)}" fill="none" stroke="currentColor" opacity=".3" stroke-width="1.5"/>'
        co2 = [f"{X(awal+i):.1f},{Y(riwayat_co2[i]):.1f}" for i in range(n)]
        s += f'<polyline points="{" ".join(co2)}" fill="none" stroke="#1f6feb" stroke-width="2.5"/>'
    s += f'<line x1="{kiri}" x2="{w-10}" y1="{Y(CO2_TEORI):.1f}" y2="{Y(CO2_TEORI):.1f}" stroke="#e8590c" stroke-dasharray="6 4" stroke-width="1.5"/>'
    s += f'<text x="{w-12}" y="{Y(CO2_TEORI)-6:.1f}" text-anchor="end">teoritis {angka(CO2_TEORI,2)}%</text>'
    s += f'<text x="{(kiri+w)/2:.0f}" y="{h-10}" text-anchor="middle">biru: CO2 aktual, abu: throttle</text>'
    document.getElementById("g2").innerHTML = s


def perbarui_tampilan():
    isi("status", ecu["status"] or "Closed-loop")
    isi("tps", f"{mesin['tps']:.0f} %" + (" (ditahan)" if tombol["tahan"] else ""))
    isi("rpm", f"{mesin['rpm']:.0f}")
    document.getElementById("rpmbar").style.width = f"{mesin['rpm'] / 7000 * 100:.1f}%"
    isi("co2t", angka(CO2_TEORI, 2) + " %")
    isi("co2", angka(mesin["co2"], 2) + " %")
    isi("selisih", angka(mesin["co2"] - CO2_TEORI, 2) + " %")
    lam = mesin["lam"]
    if lam > 5:
        isi("afr", "-")
        isi("lam", "bensin berhenti")
    else:
        isi("afr", angka(lam * AFR_TEORI, 1) + " : 1")
        if abs(lam - 1) <= 0.02:
            ket = "ideal"
        elif lam > 1:
            ket = "miskin"
        else:
            ket = "kaya"
        isi("lam", angka(lam, 3) + " (" + ket + ")")
    isi("udara", angka(mesin["udara"], 2) + " g/s")
    isi("bb", angka(mesin["bb"], 3) + " g/s")
    isi("faktor", ("+" if ecu["faktor"] >= 1 else "") + angka((ecu["faktor"] - 1) * 100, 1) + " %")
    kurva_teoritis()
    kurva_riwayat()


# ---------- Loop utama ----------
hitung_tampil = 0


def tiap_langkah(*args):
    global hitung_tampil
    gerak_throttle()
    bb, perubahan_tps = langkah_ecu()
    langkah_mesin(bb, perubahan_tps)
    riwayat_co2.append(mesin["co2"])
    riwayat_tps.append(mesin["tps"])
    if len(riwayat_co2) > 300:                     # simpan 15 detik terakhir
        riwayat_co2.pop(0)
        riwayat_tps.pop(0)
    hitung_tampil = hitung_tampil + 1
    if hitung_tampil >= 2:                         # tampilan diperbarui tiap 0,1 s
        hitung_tampil = 0
        perbarui_tampilan()


# ---------- Tombol ----------
def tekan(nama, nilai):
    def fungsi(event):
        event.preventDefault()
        tombol[nama] = nilai
        if nilai:
            tombol["target"] = None
        document.getElementById(nama).classList.toggle("aktif", nilai)
    return create_proxy(fungsi)


for nama in ["naik", "turun"]:
    el = document.getElementById(nama)
    el.addEventListener("pointerdown", tekan(nama, True))
    for ev in ["pointerup", "pointerleave", "pointercancel"]:
        el.addEventListener(ev, tekan(nama, False))


def klik_tahan(event):
    tombol["tahan"] = not tombol["tahan"]
    document.getElementById("tahan").classList.toggle("aktif", tombol["tahan"])


def klik_set(event):
    try:
        v = float(document.getElementById("nilai").value)
    except ValueError:
        v = 0
    tombol["target"] = batas(v, 0, 100)
    tombol["tahan"] = True
    document.getElementById("tahan").classList.add("aktif")


def ubah_auto(event):
    ecu["auto"] = document.getElementById("auto").checked
    ecu["co2_lalu"] = None


def ubah_kthr(event):
    ecu["kthr"] = document.getElementById("kthr").checked


def ubah_inj(event):
    v = int(document.getElementById("inj").value)
    mesin["injektor"] = v / 100
    isi("injtxt", f"{v} %")


document.getElementById("tahan").addEventListener("click", create_proxy(klik_tahan))
document.getElementById("set").addEventListener("click", create_proxy(klik_set))
document.getElementById("auto").addEventListener("change", create_proxy(ubah_auto))
document.getElementById("kthr").addEventListener("change", create_proxy(ubah_kthr))
document.getElementById("inj").addEventListener("input", create_proxy(ubah_inj))

window.setInterval(create_proxy(tiap_langkah), int(DT * 1000))
</script>
</body>
</html>
