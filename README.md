# Sosyal Bot Video

adanaseo.com.tr Sosyal Medya Botu için **ücretsiz** dikey video kurgusu.

Site, `repository_dispatch` (`sob_video`) ile işi başlatır. GitHub Actions ffmpeg ile
1080x1920 video üretir (kapak başlığı, 4 sahne, Ken Burns yakınlaşma, alt yazılar,
firma kapanış kartı, isteğe bağlı müzik) ve **sob-video** sürümüne `<iş>.mp4` olarak yükler.
Site 15 dakikalık zamanlayıcıda videoyu indirip Reels, Hikâye, YouTube Shorts ve TikTok'ta paylaşır.

- Depo **herkese açık** olmalı (Actions dakikaları ücretsiz, videolar indirilebilir).
- Sitedeki anahtar: Fine-grained token, yalnız bu depo, *Contents: Read and write*.
- En yeni 60 video saklanır, eskileri silinir.
