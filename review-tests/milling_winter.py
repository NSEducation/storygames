"""Play Kirsty’s first winter and spring by touch and keyboard in Chromium.

Run python3 review-tests/milling_winter.py from the repository root.
Use --road-only for both roads and --truro-only for the two choices in Truro.
Use --farm-only to stay at Piktuk and welcome another ship.
Use --endings-only for the river and Truro choices from 32.
Use --friends-only to open the hidden path via Angus and Mary.
milling_shore.py covers the other routes out of the storehouse.
"""
import argparse
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


# Keys in MTX for the original notes, including those once available in Look closer only.
FAMILY = {'shelter', 'gown73', 'brogue', 'kertch', 'snood'}
NOTES = {
    54: {'snood', 'snowshoes'},
    51: {'stumpsP', 'logP', 'coat73', 'brogue', 'bonnet', 'gown73', 'kertch', 'snood'},
    52: {'snood', 'coat73', 'brogue', 'bonnet'},
    50: {'ships50', 'logP', 'potatoesP', 'gown73', 'brogue', 'kertch', 'snood'},
    58: {'ships58', 'gown73', 'brogue', 'kertch', 'snood', 'coat73', 'bonnet'},
    40: {'boundout', 'snood'},
    53: {'wheel', 'gown73', 'brogue', 'kertch'},
    33: {'coat73', 'brogue', 'bonnet', 'snood', 'snowshoes'},
    34: {'coat73', 'brogue', 'bonnet', 'snood'},
    30: {'coat73', 'brogue', 'bonnet', 'snood'},
    35: {'coat73', 'brogue', 'bonnet', 'snood'},
    21: FAMILY, 22: {'snood', 'snowshoes', 'moose'}, 23: FAMILY | {'snowshoes'}, 24: FAMILY,
    25: {'shelter', 'snood', 'spindle'}, 26: {'snowshoes', 'snood'}, 27: FAMILY,
    28: {'moose', 'coat73', 'brogue', 'bonnet'}, 'sK2': set(),
    29: {'shelter', 'coat73', 'bonnet', 'brogue', 'snood'},
    31: {'snood', 'toboggan'},
    32: {'potatoesP', 'logP', 'coat73', 'brogue', 'bonnet', 'gown73', 'kertch', 'snood'},
}
ANIMALS = {
    54: ('hare', 'Snowshoe hare', 'Apli’kmuj', 'geàrr', 'GYAHR'),
    51: ('beaver', 'Beaver', 'Kopit'),
    50: ('gull', 'Herring gull', 'faoileag', 'FOO-lak'),
    58: ('lobster', 'Lobster', 'giomach', 'GEE-mukh', 'Jakej'),
    33: ('moose', 'Moose', 'Tia’m'),
    21: ('chickadee', 'Chickadee', 'Jiji’kes'),
    22: ('hare', 'Snowshoe hare', 'Apli’kmuj', 'geàrr', 'GYAHR'),
    26: ('fox', 'Red fox', 'madadh-ruadh', 'MAT-ugh ROO-ugh'),
    31: ('chickadee', 'Chickadee', 'Jiji’kes'),
    32: ('squirrel', 'Red squirrel', 'feòrag', 'FYAW-rak'),
}

# Points on the painting itself (1942 × 809). A misplaced outline can
# still open the right note when tested only at the outline's centre.
POINTS = {
    54: [
        ('Piktuk', 61, 289),
        ('Piktuk', 162, 231),
        ('Piktuk', 175, 384),
        ('Piktuk', 89, 467),
        ('Piktuk', 255, 223),
        ('Birch', 1025, 85),
        ('Birch', 1053, 219),
        ('Birch', 1621, 110),
        ('Spruce', 1819, 153),
        ('Spruce', 1875, 45),
        ('Spruce', 1761, 257),
        ('Spruce', 1888, 262),
        ('Spruce', 1865, 562),
        ('Wool wraps', 444, 465),
        ('Wool wraps', 358, 697),
        ('Wool wraps', 508, 639),
        ('Wool wraps', 838, 421),
        ('Wool wraps', 1007, 656),
        ('Wool wraps', 1472, 491),
        ('Wool wraps', 1367, 607),
        ('Wool wraps', 1381, 164),
        ('Wool wraps', 1589, 759),
        ('Snowshoes', 253, 371),
        ('Snowshoes', 290, 408),
        ('Snowshoes', 377, 267),
        ('Snowshoes', 409, 229),
        ('Snowshoes', 297, 522),
        ('Snowshoes', 256, 615),
        ('Carrying cord', 339, 457),
        ('Carrying cord', 467, 361),
        ('Carrying cord', 555, 448),
        ('Kirsty', 539, 199),
        ('Kirsty', 724, 191),
        ('Kirsty', 805, 228),
        ('Kirsty', 778, 287),
        ('Kirsty', 657, 275),
        ('Kirsty', 610, 396),
        ('The Mi’kmaw girl', 1230, 277),
        ('The Mi’kmaw girl', 1274, 318),
        ('The Mi’kmaw girl', 1195, 368),
        ('The Mi’kmaw girl', 1228, 249),
        ('The Mi’kmaw girl', 1261, 133),
        ('The Mi’kmaw girl', 1337, 271),
        ('Snood', 619, 487),
        ('Snood', 649, 468),
        ('Snood', 698, 455),
        ('Snood', 617, 546),
        ('Snood', 641, 101),
        ('Snood', 696, 56),
        ('Mitten', 792, 547),
        ('Mitten', 728, 520),
        ('Mitten', 754, 466),
        ('Mitten', 817, 490),
        ('Mitten', 723, 605),
        ('An open hand', 1110, 453),
        ('An open hand', 1143, 519),
        ('An open hand', 1189, 538),
        ('An open hand', 1217, 489),
        ('An open hand', 1252, 521),
        ('The third thread', 1116, 590),
        ('The third thread', 1154, 603),
        ('The third thread', 1145, 618),
        ('The third thread', 1185, 626),
        ('The third thread', 1203, 649),
        ('hare', 1842, 430),
    ],
    51: [
        ('River', 75, 452),
        ('River', 225, 372),
        ('River', 217, 523),
        ('River', 359, 588),
        ('River', 96, 596),
        ('River', 246, 768),
        ('Green oats', 484, 375),
        ('Green oats', 537, 363),
        ('Green oats', 845, 357),
        ('Stumps', 492, 299),
        ('Stumps', 332, 352),
        ('Stumps', 920, 389),
        ('Stumps', 1353, 321),
        ('Log house', 835, 162),
        ('Log house', 851, 227),
        ('Log house', 944, 158),
        ('Smoke', 962, 88),
        ('Smoke', 1021, 68),
        ('Smoke', 1115, 43),
        ('Coat and breeches', 597, 244),
        ('Coat and breeches', 715, 231),
        ('Coat and breeches', 630, 423),
        ('Coat and breeches', 737, 499),
        ('Brogues', 649, 714),
        ('Brogues', 753, 687),
        ('Father', 662, 107),
        ('Father', 688, 323),
        ('Bonnet', 637, 52),
        ('Gown and apron', 1430, 655),
        ('Gown and apron', 1565, 694),
        ('Gown and apron', 1834, 733),
        ('Gown and apron', 1355, 490),
        ('Gown and apron', 1216, 636),
        ('Gown and apron', 906, 749),
        ('Kirsty', 1156, 268),
        ('Kirsty', 1191, 340),
        ('Kirsty', 1174, 213),
        ('Snood', 1093, 501),
        ('Snood', 1140, 538),
        ('Snood', 1054, 211),
        ('Snood', 1118, 141),
        ('Roots', 953, 643),
        ('Roots', 1012, 718),
        ('Roots', 1084, 741),
        ('Roots', 1096, 779),
        ('Mother', 1467, 193),
        ('Mother', 1527, 233),
        ('Mother', 1661, 163),
        ('Mother', 1762, 265),
        ('Mother', 1643, 419),
        ('Mother', 1651, 542),
        ('Linen cap', 1767, 56),
        ('Linen cap', 1865, 109),
        ('Linen cap', 1878, 208),
        ('beaver', 273, 686),
    ],
    52: [
        ('Truro', 813, 350),
        ('Truro', 909, 382),
        ('Truro', 757, 432),
        ('Farm road', 729, 519),
        ('Farm road', 620, 567),
        ('Farm road', 566, 687),
        ('Farm road', 608, 773),
        ('Farm road', 388, 607),
        ('Maple leaves', 194, 150),
        ('Maple leaves', 375, 65),
        ('Maple leaves', 504, 28),
        ('Maple leaves', 605, 28),
        ('Log house', 267, 287),
        ('Log house', 354, 387),
        ('Log house', 165, 380),
        ('Log house', 243, 359),
        ('Chimney', 326, 198),
        ('Chimney', 338, 234),
        ('Barn', 615, 380),
        ('Barn', 667, 398),
        ('Barn', 640, 335),
        ('Rail fence', 305, 488),
        ('Rail fence', 137, 498),
        ('Rail fence', 619, 469),
        ('Rail fence', 868, 462),
        ('Puddle', 341, 675),
        ('Puddle', 331, 701),
        ('Puddle', 409, 769),
        ('Coat and breeches', 481, 398),
        ('Coat and breeches', 531, 471),
        ('Coat and breeches', 480, 537),
        ('Bonnet', 508, 275),
        ('Bonnet', 480, 280),
        ('Brogues', 474, 667),
        ('Brogues', 505, 653),
        ('Gown and apron', 1386, 398),
        ('Gown and apron', 1334, 495),
        ('Gown and apron', 1211, 765),
        ('Gown and apron', 1285, 771),
        ('Gown and apron', 1562, 465),
        ('Kirsty', 1440, 163),
        ('Kirsty', 1423, 212),
        ('Kirsty', 1299, 110),
        ('Kirsty', 1222, 472),
        ('Snood', 1391, 96),
        ('Snood', 1351, 137),
        ('Snood', 1314, 194),
        ('Snood', 1260, 279),
        ('Snood', 1242, 311),
        ('Water pail', 1457, 634),
        ('Water pail', 1493, 743),
        ('Water pail', 1423, 779),
        ('Water pail', 1551, 715),
        ('White birch', 1725, 223),
        ('White birch', 1824, 129),
        ('White birch', 1780, 464),
        ('White birch', 1865, 696),
        ('White birch', 1006, 382),
        ('White birch', 1090, 502),
    ],
    50: [
        ('Piktuk', 90, 480),
        ('Piktuk', 151, 507),
        ('Piktuk', 283, 429),
        ('Ships', 158, 410),
        ('Ships', 187, 453),
        ('Log house', 449, 388),
        ('Log house', 524, 337),
        ('Log house', 961, 114),
        ('Log house', 1893, 89),
        ('Door frame', 1050, 99),
        ('Door frame', 1061, 486),
        ('Potatoes', 93, 582),
        ('Potatoes', 243, 655),
        ('Potatoes', 104, 693),
        ('Gown and apron', 635, 377),
        ('Gown and apron', 791, 440),
        ('Gown and apron', 618, 709),
        ('Gown and apron', 959, 412),
        ('Brogues', 403, 636),
        ('Brogues', 465, 653),
        ('Kirsty', 786, 174),
        ('Kirsty', 824, 235),
        ('Linen cap', 630, 123),
        ('Linen cap', 701, 47),
        ('Loose wool', 793, 636),
        ('Loose wool', 841, 565),
        ('Loose wool', 744, 702),
        ('The older learner', 1408, 186),
        ('The older learner', 1354, 370),
        ('The older learner', 1504, 612),
        ('The older learner', 1280, 699),
        ('Snood', 1594, 188),
        ('Snood', 1579, 233),
        ('The younger learner', 1786, 395),
        ('The younger learner', 1856, 636),
        ('The younger learner', 1677, 579),
        ('The thread', 1160, 179),
        ('The thread', 1182, 326),
        ('The thread', 1184, 401),
        ('Drop spindle', 1185, 488),
        ('Drop spindle', 1183, 571),
        ('Drop spindle', 1180, 629),
        ('Drop spindle', 1185, 683),
        ('gull', 211, 137),
    ],
    58: [
        ('Piktuk', 1490, 390),
        ('Piktuk', 1820, 410),
        ('Ships', 1767, 269),
        ('Ships', 1721, 190),
        ('Log house', 324, 109),
        ('Log house', 221, 80),
        ('Tree stumps', 105, 265),
        ('Tree stumps', 360, 317),
        ('The younger child', 216, 305),
        ('The younger child', 246, 478),
        ('The younger child', 159, 622),
        ('Gown and apron', 566, 246),
        ('Gown and apron', 564, 546),
        ('Gown and apron', 482, 630),
        ('Kirsty', 662, 134),
        ('Linen cap', 588, 83),
        ('A new arrival', 857, 157),
        ('A new arrival', 841, 292),
        ('A new arrival', 835, 525),
        ('A new arrival', 798, 762),
        ('Snood', 929, 305),
        ('Sharing the load', 695, 360),
        ('Sharing the load', 681, 443),
        ('Sharing the load', 746, 277),
        ('Coat and breeches', 1105, 375),
        ('Coat and breeches', 1242, 320),
        ('Coat and breeches', 1103, 236),
        ('Bonnet', 1151, 104),
        ('Looking back', 1192, 143),
        ('Brogues', 1037, 610),
        ('Sea chest', 1252, 554),
        ('Sea chest', 1246, 476),
        ('Seaweed', 1162, 742),
        ('Seaweed', 1857, 641),
        ('lobster', 1720, 718),
    ],
    40: [
        ('Bound out', 586, 550),
        ('Bound out', 586, 637),
        ('Bound out', 543, 650),
        ('Bound out', 313, 546),
        ('Table', 122, 772),
        ('Table', 1217, 772),
        ('Table', 1811, 788),
        ('Window', 131, 265),
        ('Jug', 74, 511),
        ('Shelf', 755, 129),
        ('Shelf', 847, 156),
        ('Shelf', 953, 168),
        ('Woman in blue', 1142, 153),
        ('Woman in blue', 1242, 402),
        ('Apron', 1272, 620),
        ('Wooden bowl', 1431, 445),
        ('Hearth', 1816, 542),
        ('Iron pot', 1816, 423),
        ('Kirsty', 548, 247),
        ('Snood', 449, 473),
        ('Cloth', 483, 730),
        ('Cloth', 448, 783),
        ('A pointing hand', 945, 644),
        ('A pointing hand', 890, 715),
        ('Spill', 784, 776),
    ],
    53: [
        ('Window', 341, 113),
        ('Hearth', 680, 373),
        ('Jug', 1842, 96),
        ('Striped blanket', 1858, 484),
        ('Gown and apron', 1026, 330),
        ('Gown and apron', 953, 738),
        ('Gown and apron', 1371, 362),
        ('Kirsty', 1237, 152),
        ('Linen cap', 1062, 86),
        ('Kirsty’s child', 1591, 334),
        ('Kirsty’s child', 1655, 584),
        ('A first try', 1475, 459),
        ('Brogues', 1804, 646),
        ('Brogues', 1880, 684),
        ('Spinning wheel', 244, 346),
        ('Spinning wheel', 379, 586),
        ('Bobbin', 481, 527),
        ('Drawing out the wool', 1230, 427),
        ('Drawing out the wool', 1304, 450),
        ('The thread', 744, 461),
        ('The thread', 842, 435),
        ('The thread', 1016, 425),
    ],
    33: [
        ('Spruce', 68, 110),
        ('Deep snow', 179, 339),
        ('Empty sacks', 408, 175),
        ('Empty sacks', 367, 435),
        ('Empty sacks', 885, 487),
        ('Coat and breeches', 576, 318),
        ('Coat and breeches', 462, 508),
        ('Coat and breeches', 351, 269),
        ('Snowshoes', 431, 643),
        ('Snowshoes', 660, 691),
        ('Snowshoes', 857, 666),
        ('Snowshoes', 1129, 726),
        ('Snowshoes', 1324, 738),
        ('Brogues', 914, 645),
        ('Brogues', 1227, 716),
        ('A mitten', 1343, 365),
        ('Kirsty', 1191, 145),
        ('Father', 519, 127),
        ('Bonnet', 474, 60),
        ('Snood', 1139, 234),
        ('moose', 1670, 265),
    ],
    34: [
        ('Kirsty', 968, 151),
        ('Father', 1542, 119),
        ('Bonnet', 1514, 58),
        ('Coat and breeches', 1508, 365),
        ('Coat and breeches', 1419, 470),
        ('Coat and breeches', 1343, 233),
        ('Brogues', 1359, 633),
        ('Brogues', 1526, 582),
        ('Snood', 985, 277),
        ('Two sacks', 1096, 336),
        ('Two sacks', 1425, 245),
        ('Snowshoes', 901, 755),
        ('Snowshoes', 1064, 747),
        ('Split wood', 181, 379),
        ('Water pail', 306, 408),
        ('Log house', 352, 294),
        ('Barn', 672, 295),
        ('The path home', 1613, 411),
    ],
    30: [
        ('Kirsty', 745, 277),
        ('Father', 1210, 226),
        ('Bonnet', 1219, 163),
        ('Coat and breeches', 1308, 348),
        ('Coat and breeches', 1205, 565),
        ('Coat and breeches', 1120, 346),
        ('Brogues', 645, 650),
        ('Snood', 825, 365),
        ('Empty sacks', 925, 582),
        ('Empty sacks', 1165, 441),
        ('Empty sacks', 1171, 273),
        ('A mitten', 608, 482),
        ('Knee-deep snow', 760, 543),
        ('Their trail', 1535, 456),
        ('Spruce', 392, 101),
        ('Father', 1210, 215),
        ('Empty sacks', 1157, 273),
    ],
    35: [
        ('Father', 912, 195),
        ('Kirsty', 1154, 177),
        ('Bonnet', 975, 125),
        ('Coat and breeches', 1108, 507),
        ('Coat and breeches', 1341, 425),
        ('Coat and breeches', 1268, 703),
        ('Coat and breeches', 1038, 296),
        ('Brogues', 1155, 751),
        ('Snood', 1340, 267),
        ('The sky', 230, 158),
        ('A mitten', 1004, 393),
        ('Empty sacks', 982, 572),
        ('Father’s hand', 1293, 537),
        ('Snowdrifts', 335, 692),
        ('Birch', 790, 310),
        ('Spruce', 1780, 400),
    ],
    22: [
        ('Snowshoes', 1198, 693), ('Snowshoes', 1400, 581), ('Snood', 737, 379),
        ('Moose', 1664, 228), ('Kirsty', 842, 224), ('A deep trail', 508, 750),
        ('Spruce', 142, 200), ('Birch', 1142, 183), ('Birch', 1244, 174),
        ('hare', 272, 612),
    ],
    25: [
        ('Shelter', 295, 103), ('Snood', 1361, 404), ('Drop spindle', 1090, 666),
        ('The Mi’kmaw girl', 568, 254), ('The third thread', 686, 384), ('Kirsty', 1108, 235),
        ('Wool', 1263, 559), ('Spruce root and birchbark', 226, 704), ('The blanket door', 142, 313),
        ('Fire', 1771, 458),
    ],
    26: [
        ('Snowshoes', 185, 540), ('Snood', 486, 332), ('The Mi’kmaw girl', 939, 154),
        ('Mittens', 1302, 322), ('Mittens', 966, 365), ('Kirsty', 650, 148), ('Bubbles', 1182, 726),
        ('The harbour', 1710, 253), ('Spruce', 129, 133), ('fox', 1665, 448), ('g2', 1744, 718),
    ],
    27: [
        ('Shelter', 282, 98), ('Gown and apron', 823, 665), ('Brogues', 90, 456),
        ('Linen cap', 617, 78), ('Snood', 246, 693), ('The Mi’kmaw girl', 1564, 353),
        ('Kirsty', 551, 400), ('Grandmother', 1244, 175), ('A mitten', 1526, 463),
        ('Mother', 822, 130),
    ],
    28: [
        ('Moose', 1728, 227), ('Coat and breeches', 287, 241), ('Bonnet', 362, 48),
        ('The Mi’kmaw hunter', 657, 71), ('Father', 412, 114), ('The call', 811, 63),
        ('Snowshoes', 537, 730), ('Snowshoes', 924, 738), ('Brogues', 253, 685),
        ('Brogues', 388, 651), ('Tracks', 113, 412), ('Birch', 968, 219),
    ],
    'sK2': [
        ('Bubbles', 779, 463), ('Bubbles', 1089, 226), ('Bubbles', 1588, 350),
        ('Ripples', 1251, 374), ('Ice', 369, 228), ('Snow', 130, 39), ('Shore stones', 221, 628),
        ('Underwater stones', 1574, 696), ('Reflections', 1584, 109),
    ],
    29: [
        ('Shelter', 161, 126), ('Bonnet', 751, 63), ('Coat and breeches', 599, 381),
        ('Coat and breeches', 1139, 355), ('Brogues', 280, 562), ('Snood', 1688, 560),
        ('Kirsty', 1473, 255), ('Father', 818, 192), ('The paper', 796, 543), ('Fire', 111, 699),
        ('The blanket door', 1148, 111),
    ],
    31: [
        ('Snood', 1510, 347), ('Toboggan', 135, 333), ('Grandmother', 664, 131),
        ('The Mi’kmaw girl', 1064, 146), ('Kirsty', 1381, 161), ('The harbour', 835, 678),
        ('The stick', 501, 557), ('A small square', 550, 626), ('Harbour ice', 1850, 107),
        ('chickadee', 1822, 606),
    ],
    32: [
        ('Potatoes', 895, 691), ('Potatoes', 1060, 707), ('Potatoes', 1215, 700),
        ('Potatoes', 1406, 700), ('Potatoes', 1558, 672), ('Log house', 1105, 350),
        ('Coat and breeches', 1626, 288), ('Brogues', 1614, 529), ('Brogues', 1279, 648),
        ('Bonnet', 1614, 140), ('Gown and apron', 477, 362), ('Gown and apron', 701, 683),
        ('Linen cap', 745, 58), ('Snood', 102, 659), ('Mother', 670, 182), ('Kirsty', 124, 337),
        ('Donald', 1394, 406), ('The harbour', 1300, 245), ('Stumps', 1831, 615),
        ('Stumps', 1118, 484), ('squirrel', 1813, 459),
    ],
}

# The snow, wildlife and light must loop together at eight seconds.
SNOW = {'winterFallFar': 8000, 'winterFallNear': 8000}
DURATIONS = {
    54: {**SNOW, 'winter-spruce': 8000, 'harbour-gleam': 2000},
    51: {'river-smoke': 4000, 'otter-ring': 2000, 'harbour-gleam': 2000, 'over-the-river': 8000, 'yard-beat': 1000},
    52: {'camp-smoke': 4000, 'over-the-barn': 8000, 'yard-beat': 1000, 'autumn-leaf': 8000},
    50: {'gull-beat': 4000, 'harbour-gleam': 2000, 'hector-glide': 8000, 'camp-smoke': 4000},
    58: {'gull-beat': 4000, 'harbour-gleam': 2000, 'arrival-gull': 8000, 'summer-pool-light': 4000},
    40: {'camp-smoke': 4000, 'camp-glow': 1000, 'camp-flame': 1000, 'camp-spark': 2000, 'truro-ember': 8000},
    53: {'camp-smoke': 4000, 'camp-glow': 1000, 'camp-flame': 1000, 'camp-spark': 2000, 'truro-ember': 8000, 'truro-leaf': 8000, 'truro-turn': 2000},
    33: {**SNOW, 'winter-spruce': 8000, 'moose-ear': 8000},
    34: {**SNOW, 'camp-smoke': 4000},
    30: {**SNOW, 'winter-spruce': 8000},
    35: {**SNOW, 'winter-spruce': 8000},
    21: {**SNOW, 'chickadee-look': 8000, 'camp-smoke': 4000, 'camp-glow': 1000},
    22: {**SNOW, 'hare-ear': 8000},
    23: {**SNOW, 'camp-glow': 1000},
    24: {**SNOW, 'camp-glow': 1000},
    25: {'camp-smoke': 4000, 'camp-glow': 1000, 'camp-flame': 1000, 'camp-spark': 2000},
    26: {**SNOW, 'winter-cloud': 8000, 'winter-spruce': 8000, 'twinkle': 2000, 'fox-brush': 8000,
         'bubble-rings': 2000},
    27: {**SNOW, 'winter-spruce': 8000},
    28: {**SNOW, 'winter-spruce': 8000, 'winter-cloud': 8000},
    'sK2': {'bubble-rings': 2000, 'rising-bead': 4000, 'pool-light': 8000},
    29: {'camp-smoke': 4000, 'camp-glow': 1000, 'camp-flame': 1000, 'camp-spark': 2000},
    31: {**SNOW, 'winter-spruce': 8000, 'harbour-gleam': 2000, 'chickadee-look': 8000},
    32: {'winter-spruce': 8000, 'harbour-gleam': 2000, 'clearing-gull': 8000, 'gull-beat': 4000,
         'squirrel-tail': 8000},
}

# Fractions of the reading view. Check different areas independently
# so moving snow cannot hide a stationary animal or a moving face.
ENVIRONMENT = {
    54: {
        'water': (0.005, 0.313, 0.108, 0.592),
        'snow': (0.455, 0.01, 0.532, 0.432),
        'spruce': (0.889, 0.137, 0.986, 0.375),
    },
    51: {
        'bird': (0.087, 0.075, 0.193, 0.192),
        'river': (0.015, 0.584, 0.132, 0.745),
        'beaver wake': (0.066, 0.868, 0.207, 0.936),
        'chimney smoke': (0.481, 0.003, 0.556, 0.121),
    },
    52: {
        'crow': (0.273, 0.142, 0.43, 0.304),
        'chimney smoke': (0.155, 0.091, 0.222, 0.226),
        'leaves': (0.306, 0.21, 0.492, 0.878),
    },
    50: {
        'gull': (0.023, 0.03, 0.208, 0.289),
        'harbour': (0.02, 0.54, 0.131, 0.628),
        'chimney smoke': (0.205, 0.204, 0.289, 0.39),
    },
    58: {
        'gull': (0.731, 0.015, 0.993, 0.136),
        'harbour': (0.782, 0.39, 0.975, 0.546),
        'tide pool': (0.821, 0.88, 0.98, 0.975),
    },
    40: {
        'hearth': (0.867, 0.603, 0.979, 0.742),
        'steam': (0.899, 0.285, 0.969, 0.465),
        'firelight on the boards': (0.911, 0.94, 0.966, 0.98),
    },
    53: {
        'hearth': (0.321, 0.391, 0.394, 0.51),
        'leaves': (0.105, 0.003, 0.19, 0.356),
    },
    33: {
        'snow': (0.34, 0.04, 0.44, 0.27),
        'spruce': (0.005, 0.04, 0.076, 0.39),
        'moose ear': (0.816, 0.25, 0.838, 0.3),
    },
    34: {
        'snow': (0.293, 0.065, 0.413, 0.423),
        'chimney smoke': (0.162, 0.001, 0.216, 0.053),
    },
    30: {
        'snow': (0.78, 0.06, 0.967, 0.36),
        'spruce': (0.09, 0.008, 0.26, 0.245),
    },
    35: {
        'snow': (0.015, 0.04, 0.38, 0.61),
        'spruce': (0.88, 0.18, 0.995, 0.54),
    },
    21: {'snow': (.69, .02, .91, .35), 'smoke': (.61, .12, .66, .24),
         'chickadee': (.88, .38, .96, .50), 'fire': (.06, .18, .09, .29)},
    22: {'snow': (.50, .02, .76, .35), 'hare': (.157, .64, .19, .715)},
    23: {'snow': (.81, .02, .99, .39), 'fire': (.08, .21, .12, .31)},
    24: {'snow': (.70, .01, .86, .08), 'fire': (.01, .19, .03, .31)},
    25: {'smoke': (0.88, 0.2, 0.96, 0.43), 'fire': (0.87, 0.45, 0.97, 0.64)},
    26: {'clouds': (0.68, 0.02, 0.97, 0.09), 'spruce': (0.035, 0.27, 0.144, 0.35),
         'snow': (0.72, 0.13, 0.96, 0.37), 'ripples': (0.53, 0.85, 0.78, 0.99),
         'fox': (0.893, 0.54, 0.935, 0.635), 'glint': (0.88, 0.85, 0.92, 0.94)},
    27: {'spruce': (0.91, 0.31, 0.965, 0.5), 'falling snow': (0.73, 0.02, 0.93, 0.21),
         'gap': (0.473, 0.31, 0.515, 0.51)},
    28: {'spruce': (0.54, 0.41, 0.64, 0.49), 'snow': (0.53, 0.04, 0.8, 0.26),
         'sky': (0.83, 0.01, 0.96, 0.05)},
    'sK2': {'reflections': (0.68, 0.1, 0.96, 0.25), 'rings': (0.19, 0.47, 0.34, 0.68),
         'bubbles': (0.36, 0.52, 0.45, 0.67), 'right pool': (0.78, 0.34, 0.93, 0.55)},
    29: {'smoke': (0.012, 0.25, 0.118, 0.592), 'fire': (0.012, 0.69, 0.09, 0.9),
         'coals': (0.008, 0.957, 0.091, 0.99)},
    31: {'spruce': (0.05, 0.02, 0.18, 0.14), 'snow': (0.931, 0.24, 0.999, 0.42),
         'water': (0.85, 0.016, 0.973, 0.096), 'chickadee': (0.92, 0.68, 0.998, 0.83)},
    32: {'spring leaves': (0.5, 0.012, 0.593, 0.105), 'gull': (0.886, 0.041, 0.995, 0.178),
         'water': (0.629, 0.27, 0.725, 0.337), 'squirrel': (0.954, 0.49, 0.985, 0.635)},
}
STILL = {
    54: {
        'Kirsty': (0.26, 0.01, 0.436, 0.405),
        'smile': (0.399, 0.309, 0.453, 0.393),
        'curl above brow': (0.449, 0.176, 0.461, 0.206),
        'snood': (0.333, 0.013, 0.391, 0.129),
        'braid': (0.296, 0.407, 0.349, 0.754),
        'mitten': (0.343, 0.543, 0.432, 0.763),
        'Kirsty’s wrap': (0.205, 0.575, 0.308, 0.949),
        'shoes': (0.159, 0.321, 0.204, 0.436),
        'frames': (0.125, 0.409, 0.169, 0.682),
        'friend': (0.575, 0.221, 0.715, 0.464),
        'eyes': (0.586, 0.271, 0.669, 0.367),
        'smile and cheek': (0.609, 0.39, 0.675, 0.488),
        'hair': (0.64, 0.117, 0.698, 0.211),
        'hand': (0.569, 0.568, 0.646, 0.689),
        'wool': (0.57, 0.72, 0.617, 0.794),
        'sleeve': (0.552, 0.853, 0.65, 0.945),
        'wrap': (0.66, 0.567, 0.802, 0.985),
        'hare': (0.916, 0.474, 0.98, 0.584),
    },
    51: {
        'Kirsty': (0.547, 0.174, 0.643, 0.46),
        'curl above brow': (0.545, 0.106, 0.567, 0.142),
        'loose curls': (0.521, 0.199, 0.553, 0.394),
        'Mother': (0.726, 0.071, 0.892, 0.445),
        'linen cap': (0.936, 0.017, 0.975, 0.189),
        'tear': (0.784, 0.289, 0.817, 0.353),
        'hand and sleeve': (0.809, 0.341, 0.865, 0.736),
        'Kirsty’s hand': (0.486, 0.818, 0.539, 0.919),
        'soil and roots': (0.534, 0.88, 0.563, 0.947),
        'snood': (0.535, 0.598, 0.584, 0.681),
        'Father': (0.301, 0.027, 0.358, 0.174),
        'hand': (0.345, 0.378, 0.371, 0.424),
        'coat': (0.332, 0.456, 0.394, 0.629),
        'shoes': (0.324, 0.817, 0.399, 0.897),
        'beaver': (0.116, 0.845, 0.169, 0.859),
    },
    52: {
        'Kirsty': (0.624, 0.014, 0.771, 0.368),
        'eye and cheek': (0.723, 0.182, 0.754, 0.256),
        'hand against bark': (0.854, 0.212, 0.893, 0.361),
        'sleeve': (0.78, 0.507, 0.847, 0.611),
        'gown': (0.669, 0.479, 0.772, 0.661),
        'braid': (0.618, 0.368, 0.65, 0.734),
        'hand on handle': (0.727, 0.724, 0.776, 0.814),
        'bucket': (0.71, 0.844, 0.8, 0.992),
        'Father': (0.214, 0.326, 0.289, 0.673),
        'trailing hand': (0.28, 0.595, 0.292, 0.638),
        'shoes': (0.235, 0.783, 0.263, 0.851),
        'tree': (0.92, 0.088, 0.967, 0.939),
    },
    50: {
        'Kirsty': (0.303, 0.07, 0.455, 0.392),
        'the learner': (0.654, 0.024, 0.781, 0.374),
        'small child': (0.867, 0.288, 0.975, 0.575),
        'Kirsty’s hands': (0.323, 0.66, 0.487, 0.842),
        'fleece': (0.395, 0.711, 0.447, 0.933),
        'both small hands': (0.855, 0.64, 0.928, 0.793),
        'snood': (0.791, 0.156, 0.844, 0.32),
        'fingers and thread': (0.551, 0.184, 0.625, 0.505),
        'the spindle': (0.595, 0.564, 0.627, 0.874),
        'open hand': (0.596, 0.89, 0.68, 0.931),
        'shoes': (0.183, 0.756, 0.247, 0.839),
        'ship': (0.062, 0.47, 0.115, 0.556),
    },
    58: {
        'Kirsty': (0.278, 0.069, 0.375, 0.275),
        'new arrival': (0.398, 0.108, 0.473, 0.26),
        'child watching the stones': (0.078, 0.32, 0.129, 0.441),
        'man looking out to sea': (0.571, 0.085, 0.634, 0.242),
        'hand on bundle': (0.374, 0.303, 0.403, 0.371),
        'other hand on bundle': (0.321, 0.52, 0.38, 0.587),
        'small hands': (0.056, 0.526, 0.18, 0.613),
        'coat and breeches': (0.549, 0.272, 0.618, 0.472),
        'chest and hand': (0.592, 0.534, 0.71, 0.713),
        'blue dress': (0.391, 0.526, 0.482, 0.822),
        'shoes': (0.212, 0.865, 0.448, 0.945),
        'ship': (0.872, 0.165, 0.952, 0.341),
    },
    40: {
        'Kirsty': (0.195, 0.08, 0.32, 0.42),
        'her ribbon': (0.196, 0.54, 0.265, 0.67),
        'hands and cloth': (0.158, 0.808, 0.39, 0.969),
        'woman in blue': (0.559, 0.058, 0.669, 0.33),
        'pointing finger': (0.455, 0.783, 0.498, 0.91),
        'bowl and hand': (0.698, 0.515, 0.79, 0.7),
        'sleeve': (0.536, 0.413, 0.595, 0.54),
        'spill': (0.398, 0.93, 0.437, 0.98),
        'window': (0.023, 0.057, 0.112, 0.601),
    },
    53: {
        'Kirsty': (0.59, 0.11, 0.666, 0.336),
        'cap': (0.544, 0.042, 0.589, 0.134),
        'child': (0.781, 0.306, 0.882, 0.523),
        'fingers': (0.725, 0.543, 0.801, 0.657),
        'wool': (0.575, 0.496, 0.683, 0.59),
        'gown and apron': (0.449, 0.743, 0.675, 0.974),
        'wheel': (0.026, 0.418, 0.15, 0.854),
        'spool': (0.201, 0.592, 0.302, 0.713),
        # Follow the sloping strand below the glow of the hearth.
        'thread at the wheel': (0.32, 0.559, 0.375, 0.636),
        'thread halfway': (0.372, 0.542, 0.394, 0.581),
        'thread by the pinch': (0.392, 0.514, 0.43, 0.562),
        'thread and fingers': (0.422, 0.467, 0.54, 0.59),
        'shoes': (0.91, 0.793, 0.977, 0.864),
    },
    33: {
        'Father’s face': (0.23, 0.123, 0.278, 0.188),
        'bonnet': (0.245, 0.056, 0.266, 0.1),
        'glove and sack': (0.192, 0.243, 0.241, 0.435),
        'glove': (0.336, 0.512, 0.35, 0.592),
        'coat and knee': (0.221, 0.463, 0.277, 0.654),
        'Kirsty’s face': (0.608, 0.119, 0.628, 0.202),
        'snood': (0.572, 0.25, 0.602, 0.307),
        'mittens and sack': (0.486, 0.432, 0.51, 0.507),
        'outstretched mitten': (0.672, 0.433, 0.693, 0.471),
        'apron': (0.524, 0.491, 0.61, 0.681),
        'snowshoes': (0.423, 0.79, 0.517, 0.865),
        'other shoe': (0.575, 0.863, 0.68, 0.926),
        'moose shoulder': (0.841, 0.313, 0.884, 0.34),
    },
    34: {
        'Kirsty’s face': (0.49, 0.158, 0.518, 0.23),
        'braid and ribbon': (0.501, 0.319, 0.521, 0.406),
        'sack': (0.549, 0.308, 0.583, 0.462),
        'mitten': (0.41, 0.52, 0.423, 0.59),
        'apron strings': (0.502, 0.472, 0.551, 0.632),
        'snowshoes': (0.439, 0.86, 0.57, 0.932),
        'Father’s bonnet': (0.776, 0.054, 0.801, 0.087),
        'Father’s face': (0.787, 0.107, 0.8, 0.14),
        'sack and shoulder': (0.713, 0.205, 0.757, 0.35),
        'glove': (0.661, 0.414, 0.68, 0.452),
        'other glove': (0.796, 0.196, 0.812, 0.225),
        'shoes': (0.691, 0.764, 0.72, 0.807),
    },
    30: {
        'braid, face and wool': (0.36, 0.245, 0.43, 0.65),
        'mitten': (0.3, 0.566, 0.332, 0.62),
        'sack': (0.43, 0.525, 0.513, 0.8),
        'bonnet and face': (0.61, 0.19, 0.65, 0.295),
        'Father': (0.579, 0.344, 0.688, 0.716),
        'hand': (0.702, 0.583, 0.719, 0.644),
        'footprints': (0.74, 0.63, 0.83, 0.86),
    },
    35: {
        'bonnet': (0.47, 0.129, 0.53, 0.196),
        'Father’s face': (0.445, 0.195, 0.524, 0.316),
        'Kirsty’s face': (0.572, 0.114, 0.645, 0.229),
        'snood and braid': (0.667, 0.17, 0.711, 0.393),
        'mitten': (0.498, 0.43, 0.545, 0.516),
        'glove and knee': (0.597, 0.531, 0.692, 0.738),
        'sacks': (0.463, 0.62, 0.54, 0.809),
        'stocking and shoe': (0.571, 0.825, 0.624, 0.958),
        'wrap': (0.702, 0.29, 0.761, 0.433),
    },
    21: {'Mother': (.095, .01, .26, .37), 'blanket and hand': (.01, .35, .06, .55), 'Donald': (.11, .48, .27, .98),
         'Kirsty': (.32, .20, .49, .74), 'mitten': (.45, .66, .54, .85)},
    22: {'Kirsty': (.38, .20, .46, .80), 'snood': (.34, .42, .41, .57),
         'wrap and apron': (.26, .48, .42, .86), 'hand in snow': (.47, .65, .56, .75)},
    23: {'blanket and hand': (.13, .12, .21, .32), 'Mother': (.27, .12, .37, .39),
         'Kirsty': (.11, .46, .31, .96), 'grandmother': (.47, .15, .55, .82),
         'girl': (.64, .21, .705, .76), 'toboggan': (.60, .85, .75, .94)},
    24: {'Kirsty and her ribbon': (.04, .17, .29, .94), 'Mother': (.33, .13, .43, .42),
         'hand on heart': (.33, .51, .40, .68), 'grandmother': (.57, .16, .67, .63),
         'girl': (.75, .28, .97, .96), 'hands and meat': (.35, .70, .65, .89)},
    25: {'girl': (0.21, 0.12, 0.33, 0.55), 'thread': (0.22, 0.29, 0.45, 0.75),
         'Kirsty': (0.52, 0.09, 0.66, 0.43), 'spindle': (0.49, 0.46, 0.77, 0.96)},
    26: {'girl': (0.44, 0.05, 0.53, 0.31), 'Kirsty': (0.25, 0.1, 0.36, 0.31),
         'hands': (0.3, 0.54, 0.37, 0.66), 'ribbon': (0.226, 0.38, 0.286, 0.48),
         'mittens': (0.47, 0.39, 0.54, 0.51), 'raised mitten': (0.65, 0.39, 0.71, 0.45),
         'skirt': (0.44, 0.56, 0.64, 0.77), 'snowshoes': (0.03, 0.62, 0.18, 0.83)},
    27: {'Kirsty': (0.17, 0.34, 0.35, 0.96), 'Mother': (0.29, 0.02, 0.42, 0.31),
         'apron and sleeve': (0.34, 0.62, 0.43, 0.99), 'girl': (0.78, 0.31, 0.85, 0.5),
         'mitten': (0.78, 0.54, 0.81, 0.62), 'grandmother': (0.6, 0.06, 0.69, 0.65),
         'folded hands': (0.61, 0.66, 0.72, 0.77)},
    28: {'Father': (0.16, 0.02, 0.23, 0.64), 'teacher': (0.315, 0.03, 0.37, 0.68),
         'bonnet': (0.146, 0.003, 0.23, 0.121), 'cone': (0.365, 0.005, 0.465, 0.145),
         'hand': (0.425, 0.454, 0.454, 0.535),
         'bindings': (0.108, 0.76, 0.482, 0.96)},
    'sK2': {'snow': (0.01, 0.01, 0.39, 0.12), 'ice': (0.01, 0.22, 0.23, 0.31),
         'stone': (0.02, 0.74, 0.17, 0.91)},
    29: {'shoes': (0.094, 0.586, 0.214, 0.8), 'Father and bonnet': (0.31, 0.007, 0.49, 0.43),
         'paper and hand': (0.288, 0.54, 0.465, 0.76), 'coat and knees': (0.19, 0.33, 0.67, 0.99),
         'other hand': (0.45, 0.81, 0.528, 0.99), 'Kirsty': (0.702, 0.044, 0.979, 0.992),
         'ribbon': (0.812, 0.654, 0.918, 0.832)},
    31: {'Grandmother': (0.26, 0.004, 0.43, 0.63), 'stick and hand': (0.206, 0.46, 0.275, 0.79),
         'map': (0.041, 0.704, 0.82, 0.997), 'girl': (0.462, 0.004, 0.615, 0.624),
         'Kirsty': (0.676, 0.055, 0.799, 0.736), 'mittens': (0.701, 0.525, 0.78, 0.683),
         'shawl': (0.806, 0.32, 0.9, 0.65), 'toboggan': (0.06, 0.31, 0.155, 0.421)},
    32: {'Kirsty and braid': (0.006, 0.007, 0.229, 0.995), 'Mother': (0.232, 0.014, 0.45, 0.966),
         'hand': (0.273, 0.912, 0.323, 0.985), 'Donald': (0.624, 0.394, 0.747, 0.81),
         'Father': (0.791, 0.145, 0.863, 0.682), 'house': (0.48, 0.33, 0.605, 0.56),
         'plants': (0.445, 0.828, 0.83, 0.974)},
}


def sample(art, n):
    # First two seconds for visibility. Continue through the full loop
    # to check for motion across hair, hands, clothing and held objects.
    loop = max(DURATIONS[n].values())
    # After turning motion back on, Chromium can change the antialiasing
    # on a transformed ripple or branch during its first loop. Compare
    # two successive returns to the start once those layers have painted.
    times = [0, 320, 670, 1060, 1430, 1920, *range(2200, loop, 400), loop, 2 * loop]
    # Let the browser finish pausing before seeking to the first frame.
    art.evaluate("""async el => {
        const animations = el.getAnimations({subtree:true});
        animations.forEach(a => a.pause());
        await Promise.all(animations.map(a => a.ready));
    }""")
    frames = []
    for ms in times:
        art.evaluate("""(el, t) => el.getAnimations({subtree:true}).forEach(a => {
            a.currentTime = t;
        })""", ms)
        frames.append(frame(art))
    seam = changes(frames[-2], frames[-1])
    assert not seam, (n, 'loop did not close', seam)
    w, h = frames[0].size
    for moving, regions in [(True, ENVIRONMENT[n]), (False, STILL[n])]:
        for name, (left, top, right, bottom) in regions.items():
            box = int(left*w), int(top*h), int(right*w), int(bottom*h)
            first = frames[0].crop(box)
            others = frames[1:6] if moving else frames[1:]
            delta = max(changes(first, f.crop(box)) for f in others)
            print(w, n, name, delta, 'pixels changed', flush=True)
            assert (delta >= 5 if moving else delta == 0), (w, n, name, delta)


def check(browser, width, height, replies_only=False, land_only=False, road_only=False, truro_only=False, farm_only=False, ending=None):
    phone = width == 390
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce',
                            service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    find = page.locator
    run = page.evaluate
    art = find('#sheet svg.art')
    board = find('.folio-canvas')
    label = find('.folio-text > [aria-live]')

    def press(button):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("b => b.scrollIntoView({block:'center', behavior:'instant'})")
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def at(n):
        assert run('Number(current)') == n, (width, n, run('current'), errors)
        if n in (51, 52, 53, 54, 58):
            assert run("placeAll().h.kirsty.done && !placeLive('kirsty')")
            assert run("n => JSON.parse(localStorage[KEY_FOUND]).includes(STORY[n].end)", n)
            assert not find('#undo').is_visible()
            assert run('n => STORY[n].end', n) in find('.end-name').inner_text()
        else:
            assert run("Number(placeLive('kirsty').at)") == n
        if n in NOTES:
            assert art.get_attribute('data-clachan') == str(n)
            assert art.get_attribute('role') == 'img' and art.get_attribute('aria-label')
            assert run('document.documentElement.scrollWidth <= innerWidth + 1')

    def choose(n):
        if run('STORY[current].next') == n:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            choices = run('STORY[current].c')
            i = next(j for j, c in enumerate(choices) if c[1] == n)
            press(find('#sheet button.choice').nth(i))
            assert run('RUNPATH.at(-1).label') == choices[i][0]
        at(n)

    def undo(n):
        press('#undo')
        at(n)

    def discovery(n, card):
        key, *words = ANIMALS[n]
        assert all(word in card.inner_text() for word in words), (n, card.inner_text())
        links = card.locator('a').evaluate_all('all => all.map(a => a.href)')
        if key in ('hare', 'chickadee', 'moose', 'lobster', 'beaver'):
            assert 'https://mikmaqonline.org/' in links
        if key in ('hare', 'fox', 'squirrel', 'lobster', 'gull'):
            assert 'https://www.cainntmomhathar.com/' in links
        assert run('k => PROG.chicks.filter(item => item === k).length', key) == 1
        assert run("k => JSON.parse(localStorage['milling-table-game']).chicks.includes(k)", key)

    def animal(n):
        key, name, *_ = ANIMALS[n]
        target = art.locator(f'[data-animal="{key}"]')
        assert target.get_attribute('role') == 'button' and target.get_attribute('tabindex') == '0'
        if phone:
            target.scroll_into_view_if_needed()
            box = target.locator('.winter-target').bounding_box()
            page.touchscreen.tap(box['x'] + box['width']/2, box['y'] + box['height']/2)
        else:
            press(target)
        assert target.get_attribute('aria-label') == name
        discovery(n, find('#animalpop'))
        press('#animalpop button')
        find('#toast').wait_for(state='hidden')

    def details(n):
        run("scrollTo({top:0,behavior:'instant'})")
        art.scroll_into_view_if_needed()
        if n in POINTS:
            targets = art.evaluate("""(el, points) => {
                const matrix = el.querySelector('image').getScreenCTM();
                return points.map(([name,x,y]) => {
                    const p = new DOMPoint(x,y).matrixTransform(matrix);
                    const hit = document.elementFromPoint(p.x,p.y)?.closest('[data-tip],[data-animal],[data-glint]');
                    return hit?.dataset.animal || hit?.dataset.glint || hit?.dataset.tip.split('|')[0];
                });
            }""", POINTS[n])
            assert targets == [name for name, x, y in POINTS[n]], (width, targets)
        # One detail can have several disjoint outlines. Find a
        # tappable point on each shape rather than trusting the box centre.
        tips = art.evaluate("""el => [...el.querySelectorAll('[data-tip]')].map(node => {
            const b = node.getBoundingClientRect();
            const hit = (x,y) => document.elementFromPoint(x,y)?.closest('[data-tip]') === node;
            let point = null, score = -1;
            for (let i=-5; i<=5; i++) for (let j=-5; j<=5; j++) {
                const x = Math.round(b.x+b.width*(.5+i/11));
                const y = Math.round(b.y+b.height*(.5+j/11));
                if (!hit(x,y)) continue;
                const quality = hit(x-2,y)+hit(x+2,y)+hit(x,y-2)+hit(x,y+2)-Math.hypot(i,j)/10;
                if (quality > score) {score = quality; point = [x,y];}
            }
            return [node.dataset.tip, point];
        })""")
        notes = dict.fromkeys(text for text, point in tips)
        for key in NOTES[n]:
            original = run('key => MTX[key]', key)
            assert any(text.startswith(original) for text in notes), (width, n, original, notes)
        assert not art.locator('[data-tip-off]').count()
        for text, point in tips:
            assert point, (width, n, text)
            if phone:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(*point)
            tip = find('#looktip')
            assert tip.is_visible() and tip.locator('strong').inner_text() == text.split('|')[0], text
            assert tip.locator('span').inner_text() == text.split('|')[1], text
            if phone:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(4, 80)
            assert not tip.is_visible()
        print(width, n, len(tips), 'regions,', len(notes), 'notes', flush=True)
        if n in ANIMALS and phone:
            animal(n)
        press('.folio-open')
        assert label.inner_text() == art.get_attribute('aria-label')
        assert not find('.folio-motion').is_visible()
        level = find('.folio-level')
        assert level.inner_text() == '100%'
        assert board.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        assert find('.folio-tip').count() == len(notes) + (n in ANIMALS)
        assert find('.folio-tip').evaluate_all('all => all.every(b => b.offsetHeight >= 44)')
        for text in notes:
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert find('.folio-hit').count() > 0
            assert label.inner_text() == text.replace('|', ' — ', 1)
        if n in ANIMALS:
            name = ANIMALS[n][1]
            button = name if phone else art.locator('[data-animal]').get_attribute('aria-label')
            press(find('.folio-picks').get_by_text(button, exact=True))
            discovery(n, label)
            # On a small screen the card must leave the animal in view.
            assert board.evaluate("""el => {
                const target = el.querySelector('.winter-target').getBoundingClientRect();
                const bar = el.closest('dialog').querySelector('.folio-tools').getBoundingClientRect();
                const area = el.getBoundingClientRect();
                return target.top >= Math.max(bar.bottom, area.top) && target.bottom <= area.bottom
                    && target.left >= area.left && target.right <= area.right;
            }"""), (width, n)
            assert name in find('.folio-tip').all_inner_texts()
        press('.folio-fit')
        assert level.inner_text() == '100%'
        press('.folio-zoom-in')
        assert level.inner_text() == '150%'
        if not phone:
            board.press('+')
            assert level.inner_text() == '200%'
            board.press('-')
        press('.folio-zoom-out')
        assert level.inner_text() == '100%'
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")
        if n in ANIMALS:
            animal(n)

    def motion(element, expected):
        if element is art:
            run("scrollTo({top:0,behavior:'instant'})")
        element.scroll_into_view_if_needed()
        first = frame(element)
        for delay in (220, 310, 430) if expected else (540,):
            page.wait_for_timeout(delay)
            delta = changes(first, frame(element))
            if delta:
                break
        assert (delta > 0) == expected, (width, run('current'), element, expected, delta)

    def playback(n):
        motion(art, False)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        motion(art, True)
        if n in ANIMALS:
            animal(n)
        timings = art.evaluate("""el => el.getAnimations({subtree:true}).map(a =>
            [a.animationName, a.effect.getTiming().duration])""")
        assert set(map(tuple, timings)) == set(DURATIONS[n].items()), (n, timings)
        press('.folio-open')
        motion(board, True)
        assert find('.folio-motion').get_attribute('aria-label') == 'Pause animation'
        press('.folio-motion')
        motion(board, False)
        assert find('.folio-motion').get_attribute('aria-label') == 'Play animation'
        press('.folio-motion')
        motion(board, True)
        press('.folio-close')
        for enabled in (False, True):
            if not find('#motionBtn').is_visible():
                press('#menuBtn')
            press('#motionBtn')
            assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == enabled
            motion(art, enabled)
            if not enabled:
                press('.folio-open')
                assert not find('.folio-motion').is_visible()
                motion(board, False)
                press('.folio-close')
        sample(art, n)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        motion(art, False)
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') is True

    def bubbles():
        glint = art.locator('[data-glint="g2"]')
        assert glint.get_attribute('role') == 'button' and glint.get_attribute('tabindex') == '0'
        press(glint)
        assert not glint.count()
        assert run("PROG.glints.includes('g2') && PROG.secrets.includes('sK2')")
        find('#toast').wait_for(state='hidden')
        press('button.secret:has-text("Where the water breathes")')
        assert 'The girl brings you back the next day' in find('#sheet .story').inner_text()
        assert run("PROG.visited.includes('sK2')")
        assert art.get_attribute('data-clachan') == 'sK2'
        details('sK2')
        playback('sK2')
        press('#sheet button.primary:has-text("Return to the story")')
        at(26)
        assert not glint.count()

    def greetings():
        for word, say in [('kwe’', 'GWEH'), ('Fàilte', 'FAHL-chuh')]:
            term = find('.story button.term').filter(has_text=word).first
            assert say in term.get_attribute('aria-label')
            press(term)
            assert say in find('#wordpop').inner_text()
            page.keyboard.press('Escape')
            assert not find('#wordpop').is_visible()
        assert run("['kwe', 'failte'].every(key => PROG.words.includes(key))")
        history = '.popchip:has-text("History Note")'
        press(history)
        assert 'not always been reciprocated' in find('.popwrap.open').inner_text()
        # The translucent heading used to intercept the centre of Close.
        close = find('.popwrap.open .popclose')
        if phone:
            close.tap()
        else:
            close.click()
        assert not find('.popwrap.open').count()

        size = run('sizeIx')
        if not find('#bigger').is_visible():
            press('#menuBtn')
        press('#bigger')
        assert run('sizeIx') > size
        assert run('document.documentElement.scrollWidth <= innerWidth + 1')
        press('#smaller')
        assert run('sizeIx') == size
        if find('#menuBtn').get_attribute('aria-expanded') == 'true':
            press('#menuBtn')

    def portrait(n, selector):
        key = 'kirsty' if 24 <= n <= 27 or n in (33, 54) else 'kirstyQuiet'
        if n in (50, 53, 58):
            key = 'kirstyAdult'
        assert find(selector).evaluate('(img,k) => img.src === castPlates[k] && img.naturalWidth > 0', key)

    def inspect(n):
        find('#toast').wait_for(state='hidden')
        details(n)
        playback(n)
        if n == 24:
            greetings()
        if n == 26:
            bubbles()
        portrait(n, '.cast-zoom .cast-print')
        press('.cast-zoom')
        portrait(n, '.cast-view .cast-print')
        press('.cast-close')
        press('#myJourney')
        portrait(n, '.jr-portrait')
        assert find('.jr-entry').count() == run('trail.length + 1')
        assert run('RUNPATH.at(-1).label') in find('.jr-sub').first.inner_text()
        press('.jr-close')
        if n in (51, 52, 53, 54, 58):
            page.reload(wait_until='domcontentloaded', timeout=90000)
            assert run("n => JSON.parse(localStorage[KEY_FOUND]).includes(STORY[n].end)", n)
            assert run("placeAll().h.kirsty.done && !placeLive('kirsty')")
            return
        state = '[current, trail, RUNPATH, [...PACK], PROG.chicks, PROG.words, PROG.glints, PROG.secrets, PROG.visited]'
        saved = run(state)
        page.goto(SITE + 'milling-table/?continue=kirsty', timeout=90000)
        assert run(state) == saved
        at(n)

    def collect(n, item):
        choose(n)
        press('.carry-search')
        assert run('item => PACK.has(item)', item)

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=90000)
    press('.class-start')
    for n in (4, 8, 9, 12, 13, 15, 16, 17):
        choose(n)
    collect(19, 'shell')
    collect(20, 'foodlist')
    if ending == 54:
        # The hidden ending needs the friendship AND a word learned on a
        # different journey. Try both ways of meeting and learning it.
        choose(21)
        choose(22 if phone else 23)
        choose(24)
        collect(25, 'snowshoes')
        for n in (28, 29 if phone else 31, 32):
            choose(n)
        assert find('#sheet .door.locked').is_visible()
        assert not run("knowsWords('welalin')")
        friend = 'angus' if phone else 'mary'
        page.goto(SITE + 'milling-table/#character=' + friend, timeout=90000)
        press('.class-start')
        steps = ((202, 205, 206, 207, 208, 210, 212, 214) if phone else
                 (503, 504, 505, 506, 508, 509, 510, 511, 512, 514,
                  515, 517, 518, 519, 520, 521, 522, 523))
        for n in steps:
            if run('STORY[current].next') == n:
                press('#sheet button.primary:has-text("Keep reading")')
            else:
                index = run('n => STORY[current].c.findIndex(c => c[1] === n)', n)
                assert index >= 0, (n, run('current'))
                press(find('#sheet button.choice').nth(index))
            assert run('Number(current)') == n, (n, run('current'))
        press(find('#sheet .term').filter(has_text='wela’lin').first)
        assert run("knowsWords('welalin')")
        page.goto(SITE + 'milling-table/?continue=kirsty', timeout=90000)
        at(32)
        assert run("PACK.has('snowshoes')")
        press('#sheet button.choice.door')
        at(54)
        assert run("PROG.doors.includes('32')")
        inspect(54)
        assert not errors, errors
        print(width, friend, 'word, door, hare and saved ending passed', flush=True)
        page.close()
        return

    if ending is not None:
        # The game closes the saved journey at an ending. Start the
        # next route in a fresh browser context, just as a new reader can.
        for n in (40, 32, ending):
            choose(n)
        inspect(ending)
        assert not errors, errors
        print(width, ending, 'saved ending passed', flush=True)
        page.close()
        return
    if farm_only:
        for n in (40, 32, 50):
            choose(n)
        inspect(50)
        choose(58)
        inspect(58)
        assert not errors, errors
        print(width, 'Kirsty at the door and the saved shore ending passed', flush=True)
        page.close()
        return
    if truro_only:
        choose(40)
        inspect(40)
        choose(32)
        undo(40)
        choose(53)
        inspect(53)
        assert not errors, errors
        print(width, 'both Truro choices and the saved ending passed', flush=True)
        page.close()
        return
    if road_only:
        assert not run("PACK.has('snowshoes')")
        choose(30)
        inspect(30)
        choose(35)
        inspect(35)
        choose(32)
        undo(35)
        undo(30)
        undo(20)
        # The other route also passes through 30. With the snowshoes
        # from 25 the same button leads straight to 33 instead of 35.
        for n in (21, 22, 24):
            choose(n)
        collect(25, 'snowshoes')
        for n in (24, 22, 21, 20):
            undo(n)
        choose(30)
        assert run("PACK.has('snowshoes')")
        press('#sheet button.primary:has-text("Keep reading")')
        at(33)
        assert not run("PACK.has('snowshoes')")
        inspect(33)
        collect(34, 'potatoes')
        inspect(34)
        assert run("PACK.has('potatoes')")
        choose(32)
        for n in (34, 33, 30, 20):
            undo(n)
        assert not errors, errors
        print(width, 'both roads into spring passed', flush=True)
        page.close()
        return
    choose(21)
    if not replies_only and not land_only:
        inspect(21)
    for branch in (22, 23):
        choose(branch)
        if not replies_only and not land_only:
            inspect(branch)
        choose(24)
        if branch == 22 and not replies_only and not land_only:
            inspect(24)
        for item in ('shell', 'foodlist'):
            press(f'.carry-story button[data-item="{item}"]')
            assert find('.carry-story .carry-description').inner_text().startswith(run('k => carryItem(k).name', item))
        for choice in (25, 26, 27):
            if choice == 25 and branch == 22:
                collect(25, 'snowshoes')
            else:
                choose(choice)
            if choice == 25:
                assert find('.carry-search').is_disabled() and run("PACK.has('snowshoes')")
            if branch == 22 and not land_only:
                inspect(choice)
            choose(28)
            if branch == 22 and choice == 25 and not land_only:
                inspect(28)
            if not replies_only:
                for question in (29, 31):
                    choose(question)
                    if branch == 22 and choice == 25:
                        inspect(question)
                    choose(32)
                    if branch == 22 and choice == 25 and question == 29:
                        inspect(32)
                    undo(question)
                    undo(28)
            undo(choice)
            undo(24)
        undo(branch)
        undo(21)
        assert not errors, errors
    undo(20)
    print(width, 'all routes to', 28 if replies_only else 32, 'and back passed', flush=True)
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--friends-only', action='store_true',
                       help='Learn the word in another story and play the hidden winter ending.')
    group.add_argument('--endings-only', action='store_true',
                       help='Follow the river and Truro choices to their endings.')
    group.add_argument('--farm-only', action='store_true',
                       help='Play through to the spinning lesson and the shore.')
    group.add_argument('--truro-only', action='store_true',
                       help='Try returning to Piktuk in spring and staying in Truro.')
    group.add_argument('--road-only', action='store_true',
                       help='Inspect the winter roads with and without snowshoes.')
    group.add_argument('--land-only', action='store_true',
                       help='Play both paths to the door, then inspect only 29, 31 and 32.')
    group.add_argument('--replies-only', action='store_true',
                       help='Play both paths to the door, then inspect only 25–28 and the secret shore.')
    args = parser.parse_args()
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            if args.friends_only:
                check(chromium, *size, ending=54)
                continue
            if args.endings_only:
                for n in (51, 52):
                    check(chromium, *size, ending=n)
                continue
            check(chromium, *size, replies_only=args.replies_only, land_only=args.land_only,
                  road_only=args.road_only, truro_only=args.truro_only, farm_only=args.farm_only)
        chromium.close()
