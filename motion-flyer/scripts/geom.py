# Geometry of flyer 3 (1054x1280), measured by hand
CARDS = [  # id, x0,y0,x1,y1 (top row, framed cards)
    ('alabibou', 108, 535, 242, 775),
    ('jonas',    256, 535, 390, 775),
    ('sylvie',   404, 535, 538, 775),
    ('tapsoba',  552, 535, 686, 775),
    ('ousseni',  700, 535, 834, 775),
]
CARD_R = 10
PANEL = (107, 843, 835, 1042); PANEL_R = 12
# bottom row speakers: id, center x
BOTTOM = [('tiraogo',160),('sylvain',268),('roger',372),('soulama',478),('omar',585),('bagayan',682),('neya',783)]
THEME_BOX = (107, 275, 608, 400); THEME_R = 16
THEME_PILL = (140, 266, 283, 288)
ORAT_PILL = (140, 417, 446, 452); ORAT_R = 6
CREAM_BAR = (107, 417, 126, 521)
LOGO_ICON = (103, 114, 215, 221)
COIN = (908, 615, 35)  # cx, cy, r
BADGE_PILL = (876, 640, 942, 1013)
DATEBAR = (107, 1115, 920, 1205); DATE_R = 14
SEPS = [(385, 1126, 392, 1194), (659, 1126, 666, 1194)]
# tight boxes around the names printed inside the cards / panel
NAME_BOX = {
    'alabibou': (118, 729, 232, 770), 'jonas': (283, 730, 368, 771), 'sylvie': (424, 727, 520, 770),
    'tapsoba': (568, 728, 670, 765), 'ousseni': (720, 724, 818, 770),
    'tiraogo': (128, 1004, 192, 1037), 'sylvain': (210, 1004, 332, 1037), 'roger': (348, 1004, 414, 1037),
    'soulama': (443, 1004, 518, 1037), 'omar': (545, 1004, 614, 1037), 'bagayan': (632, 1004, 724, 1037),
    'neya': (752, 1004, 815, 1037),
}
