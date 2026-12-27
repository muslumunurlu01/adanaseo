#!/usr/bin/env python3
"""Sosyal Medya Botu - ücretsiz bulut video kurgusu (GitHub Actions).

Girdi (PAYLOAD ortam değişkeni, JSON):
  is       : iş kimliği (dosya adı)           ör. g12_ab12cd34
  baslik   : video başlığı
  sahneler : [{"yazi": "...", "gorsel": "https://...", "tip": "urun"?}]  (0-5 sahne; tip=urun: gerçek ürün fotoğrafı kırpılmaz)
  kartlar  : [{"gorsel": "https://...", "tip": "urun"|"foto", "baslik": "..."}]  (0-4; logo + telefon + web basılmış görsel)
  son      : {"ad","slogan","web","telefon"}  kapanış kartı
  renk     : firma rengi (RRGGBB)
  muzik    : isteğe bağlı MP3 adresi
  sure     : sahne süresi (sn)
Çıktı: out/<is>.mp4  (1080x1920, H.264 + AAC, Reels / Hikâye / Shorts / TikTok uyumlu)
       out/<is>_k<N>.jpg (1080x1350, markalı gönderi görseli)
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


def indir(url, yol, enaz=1000):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 SosyalBot"})
    with urllib.request.urlopen(req, timeout=60) as r, open(yol, "wb") as f:
        f.write(r.read())
    return os.path.getsize(yol) > enaz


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
    kartlar = [k for k in (p.get("kartlar") or []) if k.get("gorsel")][:4]
    if not sahneler and not kartlar:
        sys.exit("Sahne / kart yok")

    son = p.get("son") or {}
    firma = (son.get("ad") or "").strip()
    web = (son.get("web") or "").strip()
    tel = (son.get("telefon") or "").strip()

    # Logo (isteğe bağlı, PNG önerilir)
    logo = None
    lurl = (son.get("logo") or "").strip()
    if lurl.startswith(("http", "file:")):
        try:
            logo = os.path.join(TMP, "logo.img")
            if not indir(lurl, logo, 60):
                logo = None
            else:
                with open(logo, "rb") as f:
                    bas = f.read(400).lower()
                if lurl.lower().split("?")[0].endswith(".svg") or b"<svg" in bas or bas.lstrip().startswith(b"<?xml"):
                    png = os.path.join(TMP, "logo.png")
                    r = subprocess.run(["rsvg-convert", "-h", "400", "-b", "none", logo, "-o", png])
                    logo = png if r.returncode == 0 and os.path.exists(png) else None
        except Exception as e:
            print("Logo indirilemedi:", e)
            logo = None

    logo_g = 0
    if logo:
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", logo],
                               stdout=subprocess.PIPE, text=True)
            lw, lh = [int(x) for x in r.stdout.strip().split(",")[:2]]
            logo_g = int(lw * 110 / lh)
            if logo_g > 520:
                logo_g = 520
        except Exception:
            logo_g = 150

    def marka(zincir_ust):
        """Her karede: üstte firma şeridi (logo + ad + web), altta telefon / web şeridi."""
        z = [f"drawbox=x=0:y=0:w=iw:h=150:color=0x{renk}@0.92:t=fill"]
        sol = (logo_g + 60) if logo else 0
        if logo:
            # Logo firma adını zaten taşıyor: yanına yalnız web adresi (sağa yaslı)
            if web:
                tw = yaz(f"m{_sayac[0]}b.txt", web); _sayac[0] += 1
                z.append(f"drawtext=fontfile='{FONT2}':textfile='{esc(tw)}':expansion=none:fontcolor=white:fontsize=34:x=w-text_w-36:y=58")
        else:
            if firma:
                tf = yaz(f"m{_sayac[0]}a.txt", firma); _sayac[0] += 1
                z.append(f"drawtext=fontfile='{FONT}':textfile='{esc(tf)}':expansion=none:fontcolor=white:fontsize=54:x=(w-text_w)/2:y=26")
            if web:
                tw = yaz(f"m{_sayac[0]}b.txt", web); _sayac[0] += 1
                z.append(f"drawtext=fontfile='{FONT2}':textfile='{esc(tw)}':expansion=none:fontcolor=white@0.92:fontsize=34:x=(w-text_w)/2:y=92")
        alt = "   ".join(x for x in [("☎ " + tel) if tel else "", web] if x)
        if alt:
            z.append(f"drawbox=x=0:y=ih-110:w=iw:h=110:color=0x{renk}@0.92:t=fill")
            ta = yaz(f"m{_sayac[0]}c.txt", alt); _sayac[0] += 1
            z.append(f"drawtext=fontfile='{FONT}':textfile='{esc(ta)}':expansion=none:fontcolor=white:fontsize=40:x=(w-text_w)/2:y=h-75")
        return zincir_ust + z

    def kodla(girdiler, zincir, cikti, kare):
        """zincir: [0:v] üzerinde uygulanacak filtreler; logo varsa sol üste bindirilir."""
        if logo:
            fc = (f"[0:v]{','.join(zincir)}[v0];[1:v]scale=-2:110,format=rgba[lg];"
                  f"[v0][lg]overlay=30:20:format=auto,format=yuv420p[v]")
            girdi = girdiler + ["-i", logo]
        else:
            fc = f"[0:v]{','.join(zincir)},format=yuv420p[v]"
            girdi = girdiler
        run(["ffmpeg", "-y"] + girdi + ["-filter_complex", fc, "-map", "[v]", "-frames:v", str(kare), "-r", str(FPS),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", cikti])

    def urun_zemin(img, cikti, gw, gh, kutu_w, kutu_h, merkez_y):
        """Ürün fotoğrafı: kırpmadan, beyaz çerçeve içinde, kendi bulanık görüntüsünden zemin üstünde."""
        fc = (f"[0:v]scale={gw}:{gh}:force_original_aspect_ratio=increase,crop={gw}:{gh},boxblur=28:3,eq=brightness=-0.06:saturation=1.1[bg];"
              f"[0:v]scale={kutu_w}:{kutu_h}:force_original_aspect_ratio=decrease,pad=iw+56:ih+56:28:28:white[fg];"
              f"[bg][fg]overlay=(W-w)/2:{merkez_y}-h/2")
        run(["ffmpeg", "-y", "-i", img, "-filter_complex", fc, "-frames:v", "1", cikti])
        return cikti

    def ust_golge(z, yukseklik):
        """Üstte yumuşak koyu geçiş (logo ve yazı her fotoğrafta okunur; kutu değil)."""
        adim = 20
        for k in range(adim):
            a = 0.42 * (1 - k / adim)
            z.append(f"drawbox=x=0:y={k * yukseklik // adim}:w=iw:h={yukseklik // adim + 1}:color=black@{a:.2f}:t=fill")
        return z

    # ---- Markalı gönderi görselleri (kartlar) ----
    KW, KH = 1080, 1350
    for i, k in enumerate(kartlar):
        img = os.path.join(TMP, f"k{i}.img")
        if not indir(k["gorsel"], img):
            sys.exit(f"Kart görseli indirilemedi: {k['gorsel']}")
        kb = (k.get("baslik") or "").strip()
        if k.get("tip") == "urun":
            taban = urun_zemin(img, os.path.join(TMP, f"k{i}z.png"), KW, KH, 900, 860 if kb else 940, 700 if kb else 705)
            z = []
        else:
            taban = img
            z = [f"scale={KW}:{KH}:force_original_aspect_ratio=increase,crop={KW}:{KH}"]
        z = ust_golge(z, 230)
        if kb:
            z.append(f"drawbox=x=0:y=ih-110-150:w=iw:h=150:color=black@0.55:t=fill")
            z += satirlar(kb, 34, 46, "h-185", golge=False)
        alt = "   ".join(x for x in [("☎ " + tel) if tel else "", web] if x)
        if alt:
            z.append(f"drawbox=x=0:y=ih-110:w=iw:h=110:color=0x{renk}@0.94:t=fill")
            ta = yaz(f"kc{i}.txt", alt)
            z.append(f"drawtext=fontfile='{FONT}':textfile='{esc(ta)}':expansion=none:fontcolor=white:fontsize=44:x=(w-text_w)/2:y=h-78")
        if not logo and firma:
            tf = yaz(f"ka{i}.txt", firma)
            z.append(f"drawtext=fontfile='{FONT}':textfile='{esc(tf)}':expansion=none:fontcolor=white:fontsize=50:borderw=3:bordercolor=black@0.5:x=40:y=40")
        hedefk = os.path.join(OUT, f"{is_id}_k{i}.jpg")
        if logo:
            fc = (f"[0:v]{','.join(z)}[v0];[1:v]scale=-2:120,format=rgba,split[lg][lgs];"
                  f"[lgs]colorchannelmixer=rr=0:gg=0:bb=0:aa=0.35,boxblur=6:1[gl];"
                  f"[v0][gl]overlay=40:38:format=auto[v1];[v1][lg]overlay=36:32:format=auto,format=yuvj444p[v]")
            run(["ffmpeg", "-y", "-i", taban, "-i", logo, "-filter_complex", fc, "-map", "[v]", "-frames:v", "1", "-q:v", "2", hedefk])
        else:
            run(["ffmpeg", "-y", "-i", taban, "-vf", ",".join(z + ["format=yuvj444p"]), "-frames:v", "1", "-q:v", "2", hedefk])
        print("Kart:", hedefk, os.path.getsize(hedefk), "bayt")

    if not sahneler:
        print("Yalnız kart istendi; video yok.")
        return

    parcalar = []
    baslik = (p.get("baslik") or "").strip()
    sureler = []
    for i, s in enumerate(sahneler):
        img = os.path.join(TMP, f"s{i}.img")
        if not indir(s["gorsel"], img):
            sys.exit(f"Görsel indirilemedi: {s['gorsel']}")
        kare = sure * FPS
        if s.get("tip") == "video":
            # Yapay zekâ klibi: kendi hareketiyle oynar (en çok 8 sn), üstüne yazı + marka şeritleri
            try:
                r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", img], stdout=subprocess.PIPE, text=True)
                ks = max(3.0, min(float(r.stdout.strip() or 0), 8.0))
            except Exception:
                ks = float(sure)
            kare = int(ks * FPS)
            zincir = [f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
                      "drawbox=x=0:y=ih-660:w=iw:h=550:color=black@0.45:t=fill"]
            zincir += satirlar(s.get("yazi", ""), 22, 60, "h-390")
            if i == 0 and baslik:
                zincir.append(f"drawbox=x=0:y=150:w=iw:h=260:color=0x{renk}@0.85:t=fill")
                zincir += satirlar(baslik, 26, 58, "280", golge=False)
            zincir = marka(zincir)
            zincir += ["fade=t=in:st=0:d=0.35", f"fade=t=out:st={ks-0.35:.2f}:d=0.35"]
            cikti = os.path.join(TMP, f"p{i}.mp4")
            kodla(["-i", img], zincir, cikti, kare)
            parcalar.append(cikti)
            sureler.append(ks)
            continue
        sureler.append(sure)
        urun = s.get("tip") == "urun"
        if urun:
            # Ürün kırpılmaz: başlık kutusunun altına, yazı bandının üstüne sığdırılır
            img = urun_zemin(img, os.path.join(TMP, f"s{i}z.png"), W, H, 940, 780, 840)
        # Ken Burns: hafif yakınlaşma / uzaklaşma (tek kare girdi); ürün karesinde çok hafif
        if urun:
            z = "min(zoom+0.0004,1.05)" if i % 4 == 0 else "if(eq(on,0),1.05,max(zoom-0.0004,1.0))"
        else:
            z = "min(zoom+0.0010,1.15)" if i % 2 == 0 else "if(eq(on,0),1.15,max(zoom-0.0010,1.0))"
        zincir = [
            f"scale={int(W*1.2)}:{int(H*1.2)}:force_original_aspect_ratio=increase,crop={int(W*1.2)}:{int(H*1.2)}",
            f"zoompan=z='{z}':d={kare}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS}",
            "drawbox=x=0:y=ih-660:w=iw:h=550:color=black@0.45:t=fill",
        ]
        zincir += satirlar(s.get("yazi", ""), 22, 60, "h-390")
        if i == 0 and baslik and urun:
            zincir.append(f"drawbox=x=0:y=150:w=iw:h=260:color=0x{renk}@0.85:t=fill")
            zincir += satirlar(baslik, 26, 58, "280", golge=False)
        elif i == 0 and baslik:
            zincir.append(f"drawbox=x=0:y=150:w=iw:h=440:color=0x{renk}@0.80:t=fill")
            zincir += satirlar(baslik, 20, 70, "370", golge=False)
        zincir = marka(zincir)
        zincir += ["fade=t=in:st=0:d=0.35", f"fade=t=out:st={sure-0.35}:d=0.35"]
        cikti = os.path.join(TMP, f"p{i}.mp4")
        kodla(["-i", img], zincir, cikti, kare)
        parcalar.append(cikti)

    # Kapanış kartı
    zincir = satirlar(firma, 18, 84, "h/2-230", golge=False)
    zincir += satirlar(son.get("slogan", ""), 26, 50, "h/2-40", font=FONT2, golge=False)
    zincir += satirlar(web, 28, 56, "h/2+170", golge=False)
    zincir += satirlar(tel, 28, 56, "h/2+260", golge=False)
    zincir += ["drawbox=x=(iw-600)/2:y=ih/2+80:w=600:h=4:color=white@0.7:t=fill", "fade=t=in:st=0:d=0.4"]
    cikti = os.path.join(TMP, "son.mp4")
    if logo:
        fc = (f"[0:v]{','.join(zincir)}[v0];[1:v]scale='min(800,iw*240/ih)':-2,format=rgba[lg];"
              f"[v0][lg]overlay=(W-w)/2:H/2-600:format=auto,format=yuv420p[v]")
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x{renk}:s={W}x{H}:r={FPS}:d=3", "-i", logo,
             "-filter_complex", fc, "-map", "[v]", "-t", "3", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", cikti])
    else:
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x{renk}:s={W}x{H}:r={FPS}:d=3",
             "-vf", ",".join(zincir + ["format=yuv420p"]), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", cikti])
    parcalar.append(cikti)

    liste = yaz("liste.txt", "".join(f"file '{os.path.abspath(x)}'\n" for x in parcalar))
    toplam = sum(sureler) + 3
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
