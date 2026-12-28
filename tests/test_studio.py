import os, re, shutil, subprocess, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
from studio import commun, controle, etat, histoire, medias, montage, publication, recherche, statistiques
from studio.commun import ErreurStudio

TAGS = ["#aistory", "#fruitdrama", "#fruitstory", "#pourtoi", "#histoiredefruit"]


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


def niveau(f, hz, debut):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(debut), "-t", "1.2", "-i", str(f), "-af",
                        ",".join([f"bandpass=f={hz}:width_type=h:w=30"] * 3) + ",volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    return float(re.search(r"mean_volume: (-?[\d.]+)", r)[1])


def scenario(n=8, duree=8):
    return {"titre": "Test", "resume": "r", "accroche": "a", "question_finale": "Qui ment ?", "description": "Qui ment ?",
            "hashtags": TAGS, "personnages": {"Lila": {"apparence": "red apple", "tenue": "white dress", "voix": "young voice"},
                                              "Tom": {"apparence": "kiwi", "tenue": "suit", "voix": "deep voice"}},
            "decors": {"salon": "a living room"},
            "scenes": [{"decor": "salon", "presents": ["Lila"], "action": "she cries", "camera": "slow zoom", "apport": "x",
                        "duree": duree, "dialogue": [{"qui": "Lila", "texte": "Tu m'as menti."}]} for _ in range(n)]}


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        os.environ["STUDIO_DONNEES"] = str(self.d / "donnees")

    def tearDown(self):
        shutil.rmtree(self.d)
        del os.environ["STUDIO_DONNEES"]


class Histoire(Base):
    def test_regles(self):
        self.assertEqual(histoire.valider(scenario(8, 10))[0], [])
        cas = {"scènes": lambda s: s.update(scenes=s["scenes"][:5]),
               "sans être dans l'image": lambda s: s["scenes"][2]["dialogue"].append({"qui": "Tom", "texte": "Non."}),
               "mots, trop": lambda s: s["scenes"][1]["dialogue"][0].update(texte="mot " * 40),
               "première phrase": lambda s: s["scenes"][0].update(dialogue=[]),
               "doit être une question": lambda s: s.update(question_finale="Fin.")}
        for attendu, casse in cas.items():
            s = scenario(8, 10)
            casse(s)
            self.assertIn(attendu, " ".join(histoire.valider(s)[0]))

    def test_prompts(self):
        p = histoire.prompts(scenario())["scenes"][0]["video"]
        self.assertTrue(p.startswith(histoire.RESPECT))
        self.assertIn("no music", p)
        self.assertTrue(p.endswith("mouth closed."))


class Recherche(Base):
    def idee(self, n=9.5, **k):
        return {"titre": "Le miroir", "resume": "Une cerise voit son futur", "accroche": "a", "notes": {c: n for c in recherche.CRITERES},
                "sources": [{"url": "https://x.fr", "mecanisme": "suspense"}], **k}

    def test_note(self):
        self.assertTrue(recherche.noter(self.idee())["retenue"])
        self.assertFalse(recherche.noter(self.idee(7))["retenue"])
        self.assertFalse(recherche.noter(self.idee(), ["Une cerise voit son futur dans le miroir #pourtoi"])["retenue"])
        with self.assertRaises(ErreurStudio):
            recherche.noter(self.idee(sources=[{"url": "vu sur TikTok", "mecanisme": "x"}]))


class Quotas(Base):
    def setUp(self):
        super().setUp()
        self.img, self.clip = self.d / "i.png", self.d / "c.mp4"
        ff("-f", "lavfi", "-i", "color=red:s=720x1280", "-frames:v", 1, self.img)
        ff("-f", "lavfi", "-i", "testsrc2=s=720x1280:r=24:d=8", "-f", "lavfi", "-i", "sine=d=8", "-preset", "ultrafast", self.clip)
        self.id = histoire.enregistrer(scenario(10, 8))[0]
        for n in range(1, 11):
            medias.deposer_image(self.id, n, self.img)

    def test_six_sur_dix_puis_reprise(self):
        for n in range(1, 7):
            self.assertEqual(medias.prochaine_action()["scene"], n)
            medias.deposer_clip(self.id, n, self.clip)
        r = medias.signaler_echec(self.id, 7, "Vous avez atteint votre limite")
        self.assertEqual(r["genre"], "quota")
        a = medias.prochaine_action()
        self.assertEqual((a["faire"], a["restent"]), ("attendre", [7, 8, 9, 10]))
        plus_tard = commun.maintenant() + timedelta(hours=5, minutes=3)
        with mock.patch("studio.medias.maintenant", return_value=plus_tard):
            a = medias.prochaine_action()
        self.assertEqual((a["faire"], a["scene"]), ("animation", 7))

    def test_erreurs_distinguees(self):
        self.assertEqual(medias.signaler_echec(self.id, 1, "Connexion requise : sign in")["genre"], "humain")
        self.assertEqual(medias.prochaine_action()["faire"], "prevenir_flow")
        medias.debloquer()
        g = [medias.signaler_echec(self.id, 1, "503 réseau")["genre"] for _ in range(4)]
        self.assertEqual(g, ["temporaire"] * 3 + ["humain"])
        medias.debloquer()
        for _ in range(3):
            medias.signaler_echec(self.id, 1, "refus : politique de contenu")
        self.assertEqual(medias.prochaine_action()["scene"], 2)

    def test_heure_affichee(self):
        ref = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(medias.heure_de_reprise("14:46", ref).astimezone(timezone.utc).hour, 13)
        self.assertEqual(medias.heure_de_reprise("09:46", ref).day, 29)

    def test_fichier_perdu_detecte(self):
        c = medias.deposer_clip(self.id, 1, self.clip)
        c.unlink()
        self.assertEqual(medias.prochaine_action()["scene"], 1)

    def test_mauvais_format(self):
        ff("-f", "lavfi", "-i", "color=red:s=1280x720", "-frames:v", 1, self.d / "h.png")
        with self.assertRaises(ErreurStudio):
            medias.deposer_image(self.id, 1, self.d / "h.png")


class Chaine(Base):
    def musique(self, nom, duree, vol):
        f = self.d / nom
        # deux tons : le premier marque le début du morceau
        ff("-f", "lavfi", "-i", f"sine=f=300:d=2", "-f", "lavfi", "-i", f"sine=f=1000:d={duree - 2}", "-filter_complex",
           f"[0][1]concat=n=2:v=0:a=1,volume={vol}", "-ac", 2, f)
        return montage.ajouter_musique(f, "drame", "créée pour le test")

    def test_plan_musique(self):
        self.assertEqual(self.musique("forte.wav", 120, "18dB")["intensite"], "forte")
        self.assertEqual(self.musique("douce.wav", 120, "-6dB")["intensite"], "douce")
        p = montage.plan_musique({"fichier": "forte.wav"}, 110)  # exemple de Flow : 1 min 50 / 2 min
        self.assertEqual((p["volume"], p["debut"], p["fin"], p["coupe_a_la_fin"]), (0.25, 0, 110, 10))
        self.assertEqual(montage.plan_musique({"fichier": "douce.wav"}, 110)["volume"], 0.30)
        with self.assertRaises(ErreurStudio):
            montage.plan_musique({"fichier": "douce.wav"}, 130)
        with self.assertRaises(ErreurStudio):
            montage.ajouter_musique(self.d / "douce.wav", "x", "")

    def test_bout_en_bout(self):
        clip, img = self.d / "c.mp4", self.d / "i.png"
        ff("-f", "lavfi", "-i", "color=red:s=720x1280", "-frames:v", 1, img)
        ff("-f", "lavfi", "-i", "testsrc2=s=720x1280:r=24:d=8", "-f", "lavfi", "-i", "sine=f=500:d=8", "-af", "volume=6dB", "-preset", "ultrafast", clip)
        self.musique("m.wav", 80, "-6dB")
        s = scenario(8, 8)
        s["musique"] = {"fichier": "m.wav"}
        s["scenes"][3]["transition"] = "fondu_noir"
        ident, w = histoire.enregistrer(s)
        self.assertTrue(w)
        for n in range(1, 9):
            medias.deposer_image(ident, n, img)
            medias.deposer_clip(ident, n, clip)
        f, m = montage.monter(ident)
        self.assertAlmostEqual(commun.sonder(f)["duree"], 64, delta=0.1)
        # mesuré dans le fichier final : début du morceau (300 Hz) à 0 s, à 30 % de son niveau
        for t in (0.3, 10):
            hz = 300 if t < 2 else 1000
            gain = 10 ** ((niveau(f, hz, t) - niveau(self.d / "m.wav", hz, t)) / 20)
            self.assertAlmostEqual(gain, 0.30, delta=0.02)
        r = controle.controler(ident)
        self.assertEqual(r["problemes"], ["visionnage non fait"])
        quand = (commun.maintenant() + timedelta(days=1)).isoformat()
        with self.assertRaises(ErreurStudio):
            publication.preparer(ident, "Qui ment ?", TAGS, quand, "https://x.fr/v.mp4")
        avis = {k: {"note": 9, "constat": "examiné sur la planche"} for k in controle.AVIS}
        self.assertTrue(controle.controler(ident, avis)["valide"])
        with self.assertRaises(ErreurStudio):
            publication.preparer(ident, "Qui ment ?", TAGS, quand, "https://x.fr/v.mp4", [quand, quand])
        p = publication.preparer(ident, "Qui ment ?", TAGS, quand, "https://x.fr/v.mp4")
        self.assertIs(p["info"]["tiktokData"]["isAigc"], True)
        x = {**p["info"], "id": 1, "providers": [{"network": "tiktok", "status": "PENDING"}]}
        with self.assertRaises(ErreurStudio):
            publication.confirmer(ident, {"data": []})
        with self.assertRaises(ErreurStudio):
            publication.confirmer(ident, {"data": [{**x, "tiktokData": {"isAigc": False}}]})
        self.assertFalse(etat.charger(ident)["etapes"]["programmee"])
        self.assertEqual(publication.confirmer(ident, {"data": [x]})["statut"], "programmée")
        medias.deposer_clip(ident, 1, clip)  # refaire une scène annule le contrôle
        self.assertFalse(etat.charger(ident)["etapes"]["controle"])


class Regles(Base):
    def test_hashtags(self):
        self.assertTrue(publication.legende("Qui ment ?", TAGS).endswith("#histoiredefruit"))
        for t in (TAGS[:4], TAGS + ["#fruits"], TAGS[:4] + ["#brainrot"], TAGS[:4] + [TAGS[0]]):
            with self.assertRaises(ErreurStudio):
                publication.legende("x", t)

    def test_journal_sans_secret(self):
        commun.journal("t", "api_key=abc123 et Bearer xyz987 et AIza" + "B" * 35)
        t = next(commun.dossier("journaux").glob("*.log")).read_text(encoding="utf-8")
        for secret in ("abc123", "xyz987", "AIza"):
            self.assertNotIn(secret, t)

    def test_statistiques(self):
        v = [{"video_id": "1", "video_create_datetime": "2026-12-01T10:00:00", "video_caption": "a #b", "video_duration": 90,
              "video_views_count": 1000, "video_new_followers": 20, "video_average_time_watched": 30, "video_full_watched_rate": .2,
              "video_likes": 1, "video_comments": 1, "video_shares": 1, "video_favorites": 1}]
        act = [{"audience_activity_hour": str(h), "audience_activity_count": 100 if h in (11, 12, 18, 19) else 5} for h in range(24)]
        r = statistiques.importer(v, activite=act)
        self.assertEqual(r["videos"][0]["abonnes_pour_1000"], 20)
        self.assertTrue(statistiques.rapport().exists())
        c, source = publication.creneaux_conseilles()
        self.assertEqual(len(c), 2)
        self.assertIn("mesurée", source)


if __name__ == "__main__":
    unittest.main()
