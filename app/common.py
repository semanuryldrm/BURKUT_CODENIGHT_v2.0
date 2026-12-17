"""Ortak sabitler ve hata yardımcıları.  Sorumlu: Semanur (#4)"""

DURUMLAR = {"acik", "riskli", "kapali"}
TIPLER = {"asfalt", "stabilize", "toprak"}
HAVA_BOLGELERI = {"Merkez", "Tatvan", "Ahlat", "Adilcevaz", "Hizan", "Mutki", "Güroymak"}

# TODO (#4): get_yol_or_404(db, id), get_yerlesim_or_404(db, id),
#            {"hata": "..."} formatı, 422 -> 400 exception handler
