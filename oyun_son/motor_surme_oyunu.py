"""
Motor Sürme Oyunu - Gelişmiş Sürüm
-----------------------------------
Top-down motor sürme oyunu: can sistemi, yakıt, power-up'lar, seviyeler,
gündüz/gece geçişleri ve ses efektleri içerir.

Kontroller:
  Sol/Sağ (veya A/D)   : Yönlenme
  SPACE                : Menüde başlat / Oyun bittiğinde yeniden başlat
  P                     : Duraklat / devam et
  ESC                  : Çıkış

Gereksinim: pip install pygame numpy
Klasör yapısı: motor_surme_oyunu.py ile "assets" klasörü aynı yerde olmalı.
"""

import pygame
import random
import sys
import os
import math

VARLIK_KLASORU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# ---------------- Ayarlar ----------------
GENISLIK, YUKSEKLIK = 480, 700
YOL_SOL = 110
YOL_SAG = GENISLIK - 110
SERIT_SAYISI = 3
LEVEL_ARALIK = 900  # bu kadar skorda bir seviye/atmosfer değişimi

BEYAZ = (245, 245, 245)
SIYAH = (20, 20, 20)
GRI = (75, 75, 75)
KOYU_GRI = (35, 35, 35)
KIRMIZI = (220, 50, 50)
SARI = (240, 200, 40)
MAVI = (60, 120, 220)
YESIL = (60, 200, 100)
ALTIN = (250, 210, 60)

FPS = 60

# Gökyüzü atmosfer noktaları: (üst renk, alt/ufuk renk) - gündüz, alacakaranlık, gece, şafak
GOKYUZU_ANKORLAR = [
    ((135, 206, 235), (210, 235, 245)),  # gündüz
    ((255, 140, 80), (255, 200, 130)),   # akşam
    ((10, 10, 45), (35, 35, 80)),        # gece
    ((90, 80, 150), (200, 160, 190)),    # şafak
]


def yukle_gorsel(dosya_adi, genislik, yukseklik):
    yol = os.path.join(VARLIK_KLASORU, dosya_adi)
    try:
        gorsel = pygame.image.load(yol).convert_alpha()
        return pygame.transform.smoothscale(gorsel, (genislik, yukseklik))
    except (pygame.error, FileNotFoundError):
        return None


def yukle_ses(dosya_adi):
    yol = os.path.join(VARLIK_KLASORU, dosya_adi)
    try:
        return pygame.mixer.Sound(yol)
    except (pygame.error, FileNotFoundError):
        return None


def lerp_renk(renk1, renk2, t):
    t = max(0, min(1, t))
    return tuple(int(renk1[i] + (renk2[i] - renk1[i]) * t) for i in range(3))


def parlaklik(renk):
    return sum(renk) / 3 / 255


# ---------------- Motor (Oyuncu) ----------------
class Motor:
    def __init__(self):
        self.genislik = 46
        self.yukseklik = 80
        self.x = GENISLIK // 2 - self.genislik // 2
        self.y = YUKSEKLIK - 150
        self.hiz_x = 0
        self.max_hiz_x = 6
        self.egim = 0  # görsel eğilme açısı
        self.gorsel = yukle_gorsel("motor_oyuncu.png", self.genislik, self.yukseklik)

        self.can = 3
        self.yakit = 100.0
        self.yenilmezlik_zamani = 0.0  # çarpışma sonrası kısa dokunulmazlık
        self.kalkan_zamani = 0.0        # power-up kalkanı
        self.gorunur = True

    def rect(self):
        daralt_x = 8
        daralt_y = 6
        return pygame.Rect(self.x + daralt_x, self.y + daralt_y,
                            self.genislik - 2 * daralt_x, self.yukseklik - 2 * daralt_y)

    def korumali(self):
        return self.yenilmezlik_zamani > 0 or self.kalkan_zamani > 0

    def guncelle(self, tuslar, dt):
        if tuslar[pygame.K_LEFT] or tuslar[pygame.K_a]:
            self.hiz_x = -self.max_hiz_x
        elif tuslar[pygame.K_RIGHT] or tuslar[pygame.K_d]:
            self.hiz_x = self.max_hiz_x
        else:
            self.hiz_x = 0

        self.x += self.hiz_x

        if self.x < YOL_SOL + 5:
            self.x = YOL_SOL + 5
        if self.x + self.genislik > YOL_SAG - 5:
            self.x = YOL_SAG - 5 - self.genislik

        # Eğilme animasyonu (yumuşak geçiş)
        hedef_egim = -self.hiz_x * 2.2
        self.egim += (hedef_egim - self.egim) * 0.25

        if self.yenilmezlik_zamani > 0:
            self.yenilmezlik_zamani -= dt
        if self.kalkan_zamani > 0:
            self.kalkan_zamani -= dt

        # Yenilmezlik sırasında yanıp sönme
        if self.yenilmezlik_zamani > 0:
            self.gorunur = int(self.yenilmezlik_zamani * 12) % 2 == 0
        else:
            self.gorunur = True

    def can_azalt(self, ses_carpisma):
        if self.korumali():
            return False
        self.can -= 1
        self.yenilmezlik_zamani = 1.6
        if ses_carpisma:
            ses_carpisma.play()
        return True

    def ciz(self, ekran):
        if not self.gorunur:
            return
        if self.gorsel:
            donmus = pygame.transform.rotate(self.gorsel, self.egim)
            r = donmus.get_rect(center=(self.x + self.genislik // 2, self.y + self.yukseklik // 2))
            ekran.blit(donmus, r.topleft)
        else:
            r = self.rect()
            pygame.draw.rect(ekran, KIRMIZI, r, border_radius=8)

        if self.kalkan_zamani > 0:
            merkez = (self.x + self.genislik // 2, self.y + self.yukseklik // 2)
            yaricap = int(self.genislik * 0.85)
            kalkan_yuzey = pygame.Surface((yaricap * 2, yaricap * 2), pygame.SRCALPHA)
            alfa = int(90 + 60 * math.sin(pygame.time.get_ticks() * 0.01))
            pygame.draw.circle(kalkan_yuzey, (80, 180, 255, alfa), (yaricap, yaricap), yaricap, width=4)
            ekran.blit(kalkan_yuzey, (merkez[0] - yaricap, merkez[1] - yaricap))


# ---------------- Engel (Diğer Araçlar) ----------------
ENGEL_SPRITE_DOSYALARI = ["motor_mavi.png", "motor_sari.png", "motor_yesil.png", "motor_mor.png"]
_ENGEL_GORSEL_ONBELLEK = {}


def serit_x(serit_no):
    serit_genislik = (YOL_SAG - YOL_SOL) // SERIT_SAYISI
    return YOL_SOL + serit_no * serit_genislik + serit_genislik // 2


class Engel:
    def __init__(self, hiz, seviye):
        self.genislik = 46
        self.yukseklik = 80
        self.serit = random.randint(0, SERIT_SAYISI - 1)
        self.x = serit_x(self.serit) - self.genislik // 2
        self.hedef_x = self.x
        self.y = -self.yukseklik
        self.hiz = hiz * random.uniform(0.85, 1.25)

        # Seviye arttıkça şerit değiştiren engel ihtimali artar
        self.serit_degistirir = random.random() < min(0.15 + seviye * 0.03, 0.45)
        self.degistirme_zamanlayici = random.uniform(1.0, 2.5)

        dosya = random.choice(ENGEL_SPRITE_DOSYALARI)
        if dosya not in _ENGEL_GORSEL_ONBELLEK:
            _ENGEL_GORSEL_ONBELLEK[dosya] = yukle_gorsel(dosya, self.genislik, self.yukseklik)
        self.gorsel = _ENGEL_GORSEL_ONBELLEK[dosya]
        self.renk = random.choice([MAVI, SARI, YESIL])

    def rect(self):
        daralt_x = 8
        daralt_y = 6
        return pygame.Rect(self.x + daralt_x, self.y + daralt_y,
                            self.genislik - 2 * daralt_x, self.yukseklik - 2 * daralt_y)

    def guncelle(self, dt):
        self.y += self.hiz

        if self.serit_degistirir:
            self.degistirme_zamanlayici -= dt
            if self.degistirme_zamanlayici <= 0:
                self.degistirme_zamanlayici = random.uniform(1.5, 3.0)
                yeni_serit = random.randint(0, SERIT_SAYISI - 1)
                self.hedef_x = serit_x(yeni_serit) - self.genislik // 2

        if abs(self.hedef_x - self.x) > 0.5:
            self.x += (self.hedef_x - self.x) * 0.04

    def ciz(self, ekran):
        if self.gorsel:
            donmus = pygame.transform.rotate(self.gorsel, 180)
            ekran.blit(donmus, (self.x, self.y))
        else:
            r = self.rect()
            pygame.draw.rect(ekran, self.renk, r, border_radius=8)


# ---------------- Toplanabilir Eşyalar ----------------
TOPLANABILIR_TURLERI = {
    "yakit": {"dosya": "yakit.png", "boyut": 40},
    "kalkan": {"dosya": "kalkan.png", "boyut": 40},
    "yavaslatma": {"dosya": "yavaslatma.png", "boyut": 40},
    "ikix": {"dosya": "ikix.png", "boyut": 40},
}
_TOPLANABILIR_ONBELLEK = {}


class Toplanabilir:
    def __init__(self, hiz):
        # Ağırlıklı seçim: yakıt daha sık çıksın
        self.tur = random.choices(
            ["yakit", "kalkan", "yavaslatma", "ikix"],
            weights=[0.5, 0.2, 0.15, 0.15],
        )[0]
        bilgi = TOPLANABILIR_TURLERI[self.tur]
        self.boyut = bilgi["boyut"]
        self.serit = random.randint(0, SERIT_SAYISI - 1)
        self.x = serit_x(self.serit) - self.boyut // 2
        self.y = -self.boyut
        self.hiz = hiz

        if self.tur not in _TOPLANABILIR_ONBELLEK:
            _TOPLANABILIR_ONBELLEK[self.tur] = yukle_gorsel(bilgi["dosya"], self.boyut, self.boyut)
        self.gorsel = _TOPLANABILIR_ONBELLEK[self.tur]

    def rect(self):
        return pygame.Rect(self.x, self.y, self.boyut, self.boyut)

    def guncelle(self):
        self.y += self.hiz

    def ciz(self, ekran):
        if self.gorsel:
            ekran.blit(self.gorsel, (self.x, self.y))
        else:
            pygame.draw.circle(ekran, ALTIN, self.rect().center, self.boyut // 2)


# ---------------- Yol ve Arka Plan ----------------
class Yol:
    def __init__(self):
        self.cizgi_yukseklik = 40
        self.cizgi_bosluk = 30
        self.kaydirma = 0
        self.agac_araligi = 130
        self.agac_kaydirma = 0

    def guncelle(self, hiz):
        self.kaydirma = (self.kaydirma + hiz) % (self.cizgi_yukseklik + self.cizgi_bosluk)
        self.agac_kaydirma = (self.agac_kaydirma + hiz) % self.agac_araligi

    def _agac_ciz(self, ekran, x, y, renk):
        pygame.draw.rect(ekran, (90, 60, 40), (x - 3, y + 18, 6, 14))
        pygame.draw.polygon(ekran, renk, [(x, y - 22), (x + 16, y + 18), (x - 16, y + 18)])
        pygame.draw.polygon(ekran, renk, [(x, y - 34), (x + 13, y + 2), (x - 13, y + 2)])

    def ciz(self, ekran, isik, seviye_index, gece_mi):
        agac_renk = lerp_renk((30, 110, 50), (10, 40, 25), 1 - isik)

        # Yol dışı zemin (çim)
        pygame.draw.rect(ekran, lerp_renk((70, 140, 70), (15, 35, 20), 1 - isik), (0, 0, GENISLIK, YUKSEKLIK))

        # Ağaçlar - sol ve sağ şerit boyunca
        y = -self.agac_araligi + self.agac_kaydirma
        while y < YUKSEKLIK:
            self._agac_ciz(ekran, YOL_SOL - 45, y, agac_renk)
            self._agac_ciz(ekran, YOL_SAG + 45, y, agac_renk)
            y += self.agac_araligi

        # Yol zemini
        yol_rengi = lerp_renk(GRI, (25, 25, 30), 1 - isik)
        pygame.draw.rect(ekran, yol_rengi, (YOL_SOL, 0, YOL_SAG - YOL_SOL, YUKSEKLIK))

        # Kenar bariyerleri
        pygame.draw.rect(ekran, KOYU_GRI, (YOL_SOL - 8, 0, 8, YUKSEKLIK))
        pygame.draw.rect(ekran, KOYU_GRI, (YOL_SAG, 0, 8, YUKSEKLIK))

        # Şerit çizgileri
        cizgi_rengi = lerp_renk(BEYAZ, (140, 140, 150), 1 - isik)
        serit_genislik = (YOL_SAG - YOL_SOL) // SERIT_SAYISI
        for i in range(1, SERIT_SAYISI):
            x = YOL_SOL + i * serit_genislik
            yy = -self.cizgi_yukseklik + self.kaydirma
            while yy < YUKSEKLIK:
                pygame.draw.rect(ekran, cizgi_rengi, (x - 3, yy, 6, self.cizgi_yukseklik))
                yy += self.cizgi_yukseklik + self.cizgi_bosluk

        # Gece yıldızları
        if gece_mi:
            random.seed(42)
            for _ in range(40):
                sx = random.randint(0, GENISLIK)
                sy = random.randint(0, YUKSEKLIK // 3)
                pygame.draw.circle(ekran, (255, 255, 255), (sx, sy), 1)
            random.seed()


def gokyuzu_ciz(ekran, skor):
    float_seviye = skor / LEVEL_ARALIK
    idx = int(float_seviye) % len(GOKYUZU_ANKORLAR)
    sonraki_idx = (idx + 1) % len(GOKYUZU_ANKORLAR)
    frac = float_seviye - int(float_seviye)

    ust1, alt1 = GOKYUZU_ANKORLAR[idx]
    ust2, alt2 = GOKYUZU_ANKORLAR[sonraki_idx]
    ust = lerp_renk(ust1, ust2, frac)
    alt = lerp_renk(alt1, alt2, frac)

    ufuk_y = 130
    for i in range(ufuk_y):
        renk = lerp_renk(ust, alt, i / ufuk_y)
        pygame.draw.line(ekran, renk, (0, i), (GENISLIK, i))
    pygame.draw.rect(ekran, alt, (0, ufuk_y, GENISLIK, YUKSEKLIK - ufuk_y))

    isik = parlaklik(lerp_renk(ust, alt, 0.5))
    gece_mi = idx == 2 and frac < 0.7
    return isik, idx, gece_mi


# ---------------- Arayüz Yardımcıları ----------------
def kalp_ciz(ekran, x, y, boyut, dolu):
    renk = KIRMIZI if dolu else (90, 40, 40)
    r = boyut // 2
    pygame.draw.circle(ekran, renk, (x - r // 2, y), r // 2)
    pygame.draw.circle(ekran, renk, (x + r // 2, y), r // 2)
    pygame.draw.polygon(ekran, renk, [(x - boyut // 2, y + 2), (x + boyut // 2, y + 2), (x, y + boyut // 2 + 2)])


def yakit_bari_ciz(ekran, x, y, genislik, yukseklik, oran):
    pygame.draw.rect(ekran, (40, 40, 40), (x, y, genislik, yukseklik), border_radius=4)
    renk = YESIL if oran > 0.5 else (SARI if oran > 0.2 else KIRMIZI)
    pygame.draw.rect(ekran, renk, (x, y, int(genislik * oran), yukseklik), border_radius=4)
    pygame.draw.rect(ekran, BEYAZ, (x, y, genislik, yukseklik), width=2, border_radius=4)


# ---------------- Ana Oyun ----------------
def oyunu_calistir():
    pygame.init()
    try:
        pygame.mixer.init()
    except pygame.error:
        pass

    ekran = pygame.display.set_mode((GENISLIK, YUKSEKLIK))
    pygame.display.set_caption("Motor Sürme Oyunu - Gelişmiş Sürüm")
    saat = pygame.time.Clock()

    baslik_font = pygame.font.SysFont("arial", 42, bold=True)
    yazi_font = pygame.font.SysFont("arial", 28, bold=True)
    kucuk_font = pygame.font.SysFont("arial", 20)
    mini_font = pygame.font.SysFont("arial", 16)

    ses_carpisma = yukle_ses("ses_carpisma.wav")
    ses_topla = yukle_ses("ses_topla.wav")
    ses_powerup = yukle_ses("ses_powerup.wav")
    ses_seviye = yukle_ses("ses_seviye.wav")

    def sifirla():
        return {
            "motor": Motor(),
            "yol": Yol(),
            "engeller": [],
            "toplananlar": [],
            "hiz": 5.5,
            "skor": 0,
            "engel_zamanlayici": 0,
            "toplanabilir_zamanlayici": 0,
            "durum": "menu",  # menu, oynaniyor, duraklatildi, bitti
            "bitis_sebebi": "",
            "onceki_seviye": 0,
            "yavaslatma_zamani": 0.0,
            "ikix_zamani": 0.0,
            "gecen_sure": 0.0,
        }

    d = sifirla()

    calisiyor = True
    while calisiyor:
        dt = saat.tick(FPS) / 1000.0

        for olay in pygame.event.get():
            if olay.type == pygame.QUIT:
                calisiyor = False
            if olay.type == pygame.KEYDOWN:
                if olay.key == pygame.K_ESCAPE:
                    calisiyor = False
                if olay.key == pygame.K_SPACE:
                    if d["durum"] in ("menu", "bitti"):
                        d = sifirla()
                        d["durum"] = "oynaniyor"
                if olay.key == pygame.K_p and d["durum"] in ("oynaniyor", "duraklatildi"):
                    d["durum"] = "duraklatildi" if d["durum"] == "oynaniyor" else "oynaniyor"

        tuslar = pygame.key.get_pressed()

        if d["durum"] == "oynaniyor":
            d["gecen_sure"] += dt
            m = d["motor"]

            # Yavaşlatma power-up etkisi
            hiz_carpan = 0.5 if d["yavaslatma_zamani"] > 0 else 1.0
            if d["yavaslatma_zamani"] > 0:
                d["yavaslatma_zamani"] -= dt
            if d["ikix_zamani"] > 0:
                d["ikix_zamani"] -= dt

            efektif_hiz = d["hiz"] * hiz_carpan

            d["hiz"] += 0.0025
            skor_kazanci = (2 if d["ikix_zamani"] > 0 else 1)
            d["skor"] += skor_kazanci

            m.guncelle(tuslar, dt)
            d["yol"].guncelle(efektif_hiz)

            # Yakıt tüketimi
            m.yakit -= dt * 3.2
            if m.yakit <= 0:
                m.yakit = 0
                d["durum"] = "bitti"
                d["bitis_sebebi"] = "Yakıtın bitti!"

            # Seviye atlama sesi
            simdiki_seviye = int(d["skor"] / LEVEL_ARALIK)
            if simdiki_seviye > d["onceki_seviye"]:
                d["onceki_seviye"] = simdiki_seviye
                if ses_seviye:
                    ses_seviye.play()

            # Yeni engel üret
            d["engel_zamanlayici"] += 1
            esik = max(22, 55 - int(d["hiz"]))
            if d["engel_zamanlayici"] > esik:
                d["engel_zamanlayici"] = 0
                d["engeller"].append(Engel(efektif_hiz, simdiki_seviye))

            # Yeni toplanabilir üret
            d["toplanabilir_zamanlayici"] += 1
            if d["toplanabilir_zamanlayici"] > 130:
                d["toplanabilir_zamanlayici"] = 0
                d["toplananlar"].append(Toplanabilir(efektif_hiz))

            # Engelleri güncelle
            for engel in d["engeller"][:]:
                engel.guncelle(dt)
                if engel.y > YUKSEKLIK:
                    d["engeller"].remove(engel)
                elif engel.rect().colliderect(m.rect()):
                    if m.can_azalt(ses_carpisma):
                        d["engeller"].remove(engel)
                        if m.can <= 0:
                            d["durum"] = "bitti"
                            d["bitis_sebebi"] = "Çok fazla çarpıştın!"

            # Toplanabilirleri güncelle
            for esya in d["toplananlar"][:]:
                esya.guncelle()
                if esya.y > YUKSEKLIK:
                    d["toplananlar"].remove(esya)
                elif esya.rect().colliderect(m.rect()):
                    d["toplananlar"].remove(esya)
                    if esya.tur == "yakit":
                        m.yakit = min(100, m.yakit + 35)
                        if ses_topla:
                            ses_topla.play()
                    elif esya.tur == "kalkan":
                        m.kalkan_zamani = 5.0
                        if ses_powerup:
                            ses_powerup.play()
                    elif esya.tur == "yavaslatma":
                        d["yavaslatma_zamani"] = 4.0
                        if ses_powerup:
                            ses_powerup.play()
                    elif esya.tur == "ikix":
                        d["ikix_zamani"] = 6.0
                        if ses_powerup:
                            ses_powerup.play()

        # ---------------- Çizim ----------------
        isik, sky_idx, gece_mi = gokyuzu_ciz(ekran, d["skor"])
        if d["durum"] != "menu":
            d["yol"].ciz(ekran, isik, sky_idx, gece_mi)
            for engel in d["engeller"]:
                engel.ciz(ekran)
            for esya in d["toplananlar"]:
                esya.ciz(ekran)
            d["motor"].ciz(ekran)

            # ---- Üst bilgi paneli ----
            skor_yazi = kucuk_font.render(f"Skor: {d['skor']}", True, BEYAZ)
            seviye_yazi = kucuk_font.render(f"Seviye: {int(d['skor']/LEVEL_ARALIK) + 1}", True, BEYAZ)
            ekran.blit(skor_yazi, (12, 10))
            ekran.blit(seviye_yazi, (12, 34))

            for i in range(3):
                kalp_ciz(ekran, GENISLIK - 30 - i * 28, 22, 20, i < d["motor"].can)

            yakit_bari_ciz(ekran, 12, 62, 140, 14, d["motor"].yakit / 100)
            yakit_yazi = mini_font.render("Yakıt", True, BEYAZ)
            ekran.blit(yakit_yazi, (158, 60))

            # Aktif power-up göstergeleri
            aktif_y = 84
            if d["motor"].kalkan_zamani > 0:
                t = mini_font.render(f"Kalkan: {d['motor'].kalkan_zamani:.1f}s", True, (120, 200, 255))
                ekran.blit(t, (12, aktif_y)); aktif_y += 18
            if d["yavaslatma_zamani"] > 0:
                t = mini_font.render(f"Yavaşlatma: {d['yavaslatma_zamani']:.1f}s", True, (200, 140, 255))
                ekran.blit(t, (12, aktif_y)); aktif_y += 18
            if d["ikix_zamani"] > 0:
                t = mini_font.render(f"2x Skor: {d['ikix_zamani']:.1f}s", True, ALTIN)
                ekran.blit(t, (12, aktif_y)); aktif_y += 18

        if d["durum"] == "menu":
            baslik = baslik_font.render("MOTOR SÜRME OYUNU", True, BEYAZ)
            alt1 = kucuk_font.render("Başlamak için SPACE'e bas", True, BEYAZ)
            alt2 = mini_font.render("Sol/Sağ: yönlen   P: duraklat   ESC: çıkış", True, (210, 210, 210))
            alt3 = mini_font.render("Yol üstündeki eşyaları topla: yakıt, kalkan, yavaşlatma, 2x skor", True, (210, 210, 210))
            ekran.blit(baslik, (GENISLIK // 2 - baslik.get_width() // 2, 260))
            ekran.blit(alt1, (GENISLIK // 2 - alt1.get_width() // 2, 330))
            ekran.blit(alt2, (GENISLIK // 2 - alt2.get_width() // 2, 370))
            ekran.blit(alt3, (GENISLIK // 2 - alt3.get_width() // 2, 396))

        if d["durum"] == "duraklatildi":
            karartma = pygame.Surface((GENISLIK, YUKSEKLIK), pygame.SRCALPHA)
            karartma.fill((0, 0, 0, 140))
            ekran.blit(karartma, (0, 0))
            t = baslik_font.render("DURAKLATILDI", True, BEYAZ)
            t2 = kucuk_font.render("Devam etmek için P'ye bas", True, BEYAZ)
            ekran.blit(t, (GENISLIK // 2 - t.get_width() // 2, YUKSEKLIK // 2 - 40))
            ekran.blit(t2, (GENISLIK // 2 - t2.get_width() // 2, YUKSEKLIK // 2 + 20))

        if d["durum"] == "bitti":
            karartma = pygame.Surface((GENISLIK, YUKSEKLIK), pygame.SRCALPHA)
            karartma.fill((0, 0, 0, 160))
            ekran.blit(karartma, (0, 0))
            son_yazi = yazi_font.render("OYUN BİTTİ", True, KIRMIZI)
            sebep_yazi = kucuk_font.render(d["bitis_sebebi"], True, BEYAZ)
            skor_yazi = kucuk_font.render(f"Skor: {d['skor']}   Seviye: {int(d['skor']/LEVEL_ARALIK) + 1}", True, BEYAZ)
            tekrar_yazi = kucuk_font.render("Yeniden başlamak için SPACE'e bas", True, BEYAZ)
            ekran.blit(son_yazi, (GENISLIK // 2 - son_yazi.get_width() // 2, YUKSEKLIK // 2 - 80))
            ekran.blit(sebep_yazi, (GENISLIK // 2 - sebep_yazi.get_width() // 2, YUKSEKLIK // 2 - 40))
            ekran.blit(skor_yazi, (GENISLIK // 2 - skor_yazi.get_width() // 2, YUKSEKLIK // 2))
            ekran.blit(tekrar_yazi, (GENISLIK // 2 - tekrar_yazi.get_width() // 2, YUKSEKLIK // 2 + 40))

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    oyunu_calistir()
