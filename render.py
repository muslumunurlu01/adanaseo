#!/usr/bin/env python3
"""Sosyal Medya Botu - ücretsiz bulut video kurgusu (GitHub Actions).

Girdi (PAYLOAD ortam değişkeni, JSON):
  is       : iş kimliği (dosya adı)           ör. g12_ab12cd34
  baslik   : video başlığı
  sahneler : [{"yazi": "...", "gorsel": "https://..."}]  (1-5 sahne)
  son      : {"ad","slogan","web","telefon"}  kapanış kartı
  renk     : firma rengi (RRGGBB)
  muzik    : isteğe bağlı MP3 adresi
  sure     : sahne süresi (sn)
Çıktı: out/<is>.mp4  (1080x1920, H.264 + AAC, Reels / Hikâye / Shorts / TikTok uyumlu)
"""
import json, os, re, subprocess, sys, textwrap, urllib.request

W, H, FPS = 1080, 1920, 30
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT2 = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
TMP = "tmp"
OUT = "out"


def run(cmd):
    print("+", " ".join(cmd[:6]), "...", flush=True)
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        sys.exit("ffmpeg hatası")


def indir(url, yol):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 SosyalBot"})
    with urllib.request.urlopen(req, timeout=60) as r, open(yol, "wb") as f:
        f.write(r.read())
    return os.path.getsize(yol) > 1000


def yaz(ad, metin):
    yol = os.path.join(TMP, ad)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)
    return yol


def sar(metin, n):
    metin = re.sub(r"\s+", " ", (metin or "")).strip()
    return "\n".join(textwrap.wrap(metin, n)) if metin else ""


def esc(yol):
    return yol.replace("\\", "/").replace(":", "\\:").replace("'", "")


_sayac = [0]


def satirlar(metin, n, boy, y_orta, font=None, aralik=1.3, golge=True):
    """Her satırı ayrı ortalayan drawtext zinciri. y_orta: bloğun dikey merkezi (ifade olabilir)."""
    font = font or FONT
    lines = [l for l in sar(metin, n).split("\n") if l.strip()] if metin else []
    if not lines:
        return []
    adim = int(boy * aralik)
    ust = f"({y_orta})-{len(lines) * adim // 2}"
    parcalar = []
    for k, l in enumerate(lines):
        _sayac[0] += 1
        tf = yaz(f"t{_sayac[0]}.txt", l)
        g = ":borderw=3:bordercolor=black@0.55" if golge else ""
        parcalar.append(f"drawtext=fontfile='{font}':textfile='{esc(tf)}':expansion=none:fontcolor=white:fontsize={boy}"
                        f"{g}:x=(w-text_w)/2:y={ust}+{k * adim}")
    return parcalar


def main():
    p = json.loads(os.environ.get("PAYLOAD") or "{}")
    is_id = str(p.get("is", ""))
    if not re.fullmatch(r"[a-z0-9_]{3,60}", is_id):
        sys.exit("Geçersiz iş kimliği")
    with open(os.environ["GITHUB_ENV"], "a") as f:
        f.write(f"VIDEO_IS={is_id}\n")
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)

    renk = p.get("renk") or "0f172a"
    if not re.fullmatch(r"[0-9a-fA-F]{6}", renk):
        renk = "0f172a"
    sure = max(3, min(int(p.get("sure") or 4), 6))
    sahneler = [s for s in (p.get("sahneler") or []) if s.get("gorsel")][:5]
    if not sahneler:
        sys.exit("Sahne yok")

    parcalar = []
    baslik = (p.get("baslik") or "").strip()
    for i, s in enumerate(sahneler):
        img = os.path.join(TMP, f"s{i}.img")
        if not indir(s["gorsel"], img):
            sys.exit(f"Görsel indirilemedi: {s['gorsel']}")
        kare = sure * FPS
        # Ken Burns: hafif yakınlaşma, tek kare girdiyle zoompan
        z = "min(zoom+0.0010,1.15)" if i % 2 == 0 else "if(eq(on,0),1.15,max(zoom-0.0010,1.0))"
        vf = (
            f"scale={int(W*1.2)}:{int(H*1.2)}:force_original_aspect_ratio=increase,crop={int(W*1.2)}:{int(H*1.2)},"
            f"zoompan=z='{z}':d={kare}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
            # Alt ve üst karartma (yazı okunurluğu)
            f"drawbox=x=0:y=ih-600:w=iw:h=600:color=black@0.45:t=fill"
        )
        zincir = satirlar(s.get("yazi", ""), 22, 60, "h-330")
        if i == 0 and baslik:
            vf += f",drawbox=x=0:y=0:w=iw:h=500:color=0x{renk}@0.85:t=fill"
            zincir += satirlar(p.get("baslik", ""), 20, 70, "270", golge=False)
        if zincir:
            vf += "," + ",".join(zincir)
        vf += f",fade=t=in:st=0:d=0.35,fade=t=out:st={sure-0.35}:d=0.35,format=yuv420p"
        cikti = os.path.join(TMP, f"p{i}.mp4")
        run(["ffmpeg", "-y", "-i", img, "-vf", vf, "-frames:v", str(kare), "-r", str(FPS),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", cikti])
        parcalar.append(cikti)

    # Kapanış kartı
    son = p.get("son") or {}
    zincir = satirlar(son.get("ad", ""), 18, 84, "h/2-230", golge=False)
    zincir += satirlar(son.get("slogan", ""), 26, 50, "h/2-40", font=FONT2, golge=False)
    zincir += satirlar(son.get("web", ""), 28, 56, "h/2+170", golge=False)
    zincir += satirlar(son.get("telefon", ""), 28, 56, "h/2+260", golge=False)
    vf = ",".join(zincir + ["drawbox=x=(iw-600)/2:y=ih/2+80:w=600:h=4:color=white@0.7:t=fill", "fade=t=in:st=0:d=0.4", "format=yuv420p"])
    cikti = os.path.join(TMP, "son.mp4")
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x{renk}:s={W}x{H}:r={FPS}:d=3",
         "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", cikti])
    parcalar.append(cikti)

    liste = yaz("liste.txt", "".join(f"file '{os.path.abspath(x)}'\n" for x in parcalar))
    toplam = len(sahneler) * sure + 3
    hedef = os.path.join(OUT, f"{is_id}.mp4")

    muzik = (p.get("muzik") or "").strip()
    ses = None
    if muzik.startswith("https://"):
        try:
            ses = os.path.join(TMP, "muzik.mp3")
            if not indir(muzik, ses):
                ses = None
        except Exception as e:  # müzik yoksa sessiz devam
            print("Müzik indirilemedi:", e)
            ses = None
    if ses:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", liste, "-stream_loop", "-1", "-i", ses,
             "-filter_complex", f"[1:a]volume=0.35,afade=t=out:st={toplam-1.5}:d=1.5[a]",
             "-map", "0:v", "-map", "[a]", "-t", str(toplam), "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
             "-movflags", "+faststart", hedef])
    else:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", liste, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
             "-map", "0:v", "-map", "1:a", "-t", str(toplam), "-c:v", "copy", "-c:a", "aac", "-b:a", "64k",
             "-movflags", "+faststart", hedef])
    print("Hazır:", hedef, os.path.getsize(hedef), "bayt")


if __name__ == "__main__":
    main()
