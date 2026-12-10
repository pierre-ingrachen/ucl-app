"""Non-regression : rapprochement des noms de clubs entre The Odds API et la base locale."""

import unittest

from odds import associer_cotes


class TestAssocierCotes(unittest.TestCase):
    def test_noms_differents_selon_le_fournisseur(self):
        # (noms The Odds API, noms de la base)
        cas = [
            (("Levante", "Alavés"), ("Levante", "Deportivo Alavés")),
            (("Genk", "Leuven"), ("Genk", "Oud-Heverlee Leuven")),
            (("Viking FK", "HamKam"), ("Viking", "Hamarkameratene")),
            (("WSG Tirol", "Rheindorf Altach"), ("WSG Tirol", "SCR Altach")),
            (("Nancy", "Pau FC"), ("AS Nancy Lorraine", "Pau")),
            (("Hiroshima Sanfrecce FC", "Gamba Osaka"), ("Sanfrecce Hiroshima", "Gamba Osaka")),
        ]
        for (dom_api, ext_api), (dom, ext) in cas:
            with self.subTest(match=f"{dom} - {ext}"):
                api = {"home_team": dom_api, "away_team": ext_api, "commence_time": "2026-12-12T13:00:00Z"}
                interne = {"idEvent": "1", "dateEvent": "2026-12-12", "strHomeTeam": dom, "strAwayTeam": ext}
                self.assertIn("1", associer_cotes([api], [interne]))


class TestZonesConmebol(unittest.TestCase):
    def test_zones_d_un_groupe(self):
        import main
        self.assertEqual([main.zone_championnat("4501", r, 4) for r in (1, 2, 3, 4)],
                         ["Qualifié pour les 8es", "Qualifié pour les 8es", "Barrages", "Éliminé"])
        self.assertEqual([main.zone_championnat("4724", r, 4) for r in (1, 2, 3, 4)],
                         ["Qualifié pour les 8es", "Barrages", "Éliminé", "Éliminé"])


if __name__ == "__main__":
    unittest.main()
