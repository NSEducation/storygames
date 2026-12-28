"""Catch old drawings left in the character gallery after a story is repainted."""
import base64
import hashlib
import math
import re
import shutil

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local
from milling_names import frame
from milling_winter import ENVIRONMENT, STILL


SPINDLE_STILL = {
    2: {
        'both faces, hands and spindle': (.21, 0, 1, 1),
        'Seanmhair’s sleeve': (.145, .66, .21, .99),
        'shoes': (.01, .85, .12, .98),
    },
    5: {
        'both faces and joined hands': (0, 0, .73, 1),
        'Seanmhair’s sleeve': (.73, .47, .79, .98),
        'shoes': (.86, .79, .99, .98),
    },
    6: {
        'Seanmhair and raised finger': (0, 0, .4, 1),
        'Kirsty': (.65, 0, 1, 1),
        'shoes': (.5, .77, .61, .87),
    },
    55: {
        'wheel, both spinners and spindle': (0, 0, .82, 1),
        'pot': (.907, .26, .98, .47),
        'shoes': (.85, .79, .99, .94),
    },
}
SPINDLE_FIRE = {
    2: {'fire': (0, .62, .13, .81), 'smoke': (.035, .11, .195, .57)},
    5: {'fire': (.8, .47, .93, .75), 'smoke': (.75, 0, .9, .455)},
    6: {'fire': (.415, .51, .52, .74), 'smoke': (.43, .05, .645, .46)},
    55: {'fire': (.92, .475, .998, .62), 'sparks': (.86, .34, .906, .48)},
}
CLACHAN_STILL = {
    3: {
        'family, stone and chest': (0, 0, .8, 1),
        'Donald’s sleeve': (.8, .62, .845, .99),
        'shoes': (.86, .67, .99, .835),
    },
    4: {
        'family, hands and bundle': (.135, .17, .625, 1),
        'Father’s face and bonnet': (.46, 0, .565, .2),
        'Mother’s cap': (.21, 0, .37, .18),
        'people by the church': (0, .222, .205, .49),
        'passengers and rowers': (.672, .466, .847, .589),
        'oars': (.759, .543, .845, .633),
        'distant boat': (.725, .405, .757, .44),
        'Father’s coat and hand': (.623, .72, .67, .985),
        'Hector hull and rigging': (.82, .25, .96, .39),
    },
    'sK1': {
        'church and path': (.05, .19, .5, 1),
        'gravestones': (.633, .646, .82, .92),
    },
}
CLACHAN_MOVEMENT = {
    3: {'fire': (.85, .4, .97, .57), 'smoke': (.84, .05, .968, .34)},
    4: {'gulls': (.575, 0, .98, .2), 'water': (.87, .45, 1, .68)},
    'sK1': {'gulls': (.45, 0, .99, .21), 'water': (.54, .43, .99, .58)},
}
VOYAGE_STILL = {
    7: {
        'singer, shoes and mast': (0, .135, .276, 1),
        'Kirsty’s face and braid': (.24, .16, .535, 1),
        'Kirsty’s sleeve and hand': (.452, .634, .57, .875),
        'rail': (.49, .92, .68, 1),
        'last hill and horizon': (.696, .483, 1, .575),
    },
    8: {
        'family, bundle and shoes': (0, .08, .6, 1),
        'Donald’s hand': (.34, .417, .39, .636),
        'Annie and her blanket': (.759, .065, 1, 1),
        'passengers by the hatch': (.662, .083, .815, .286),
        'seated passengers, piper and pipes': (.6, .287, .779, .896),
        'lantern base': (.608, .257, .655, .277),
    },
    9: {
        'Kirsty, Annie and rigging': (0, 0, .431, 1),
        'passengers and older dancer': (.413, .148, .578, .943),
        'Donald, dancers and deck': (.435, .383, .856, 1),
        'woman beside Donald': (.676, .18, .717, .78),
        'piper’s face and bonnet': (.764, 0, .986, .209),
        'mouth, blowpipe and drones': (.829, 0, 1, .477),
        'hands, bag and chanter': (.737, .431, .996, .99),
    },
    10: {
        'Kirsty and the cloth': (0, .085, .475, 1),
        'Donald’s face and sleeve': (.571, .146, 1, 1),
        'finger, oatcakes and wrapping': (.233, .634, .897, 1),
        'lantern base and hatch': (.49, .306, .56, .679),
    },
    11: {
        'Annie, the girl above her and the shoes': (0, 0, .2, 1),
        'Kirsty and Annie': (.193, .047, .5, 1),
        'raised hand, wool, thread and spindle': (.245, .268, .568, .98),
        'older spinner and pupil': (.625, .044, 1, 1),
        'younger pupil and both tufts of wool': (.325, .308, .859, .851),
    },
}
VOYAGE_MOVEMENT = {
    7: {'gulls': (.65, .056, .9, .396), 'whitecaps': (.61, .59, 1, .806)},
    8: {'lantern': (.608, .134, .655, .25), 'beam': (.524, 0, .741, .08)},
    9: {'birds': (.439, 0, .76, .172), 'waves': (.579, .221, .665, .334),
        'reflection': (.724, .22, .799, .305)},
    10: {'lantern': (.491, .171, .552, .3), 'drop': (.578, .056, .604, .138)},
    11: {'lantern': (.535, .115, .585, .241), 'beam': (.423, 0, .677, .04)},
}
NAMES_STILL = {
    202: {
        'Grandfather, bonnet, hands, net and needle': (0, 0, .349, .69),
        'stool, legs and brogues': (0, .69, .305, 1),
        'Angus, bed and thatch on the right': (.53, 0, 1, 1),
        'rafters above the smoke': (.349, 0, .53, .083),
    },
}
NAMES_MOVEMENT = {
    202: {
        'smoke': (.386, .393, .456, .686),
        'flame': (.363, .732, .433, .88),
        'embers': (.358, .882, .469, .955),
    },
}
HILL_STILL = {
    203: {
        'Angus’s bonnet, curls, face and coat': (.731, 0, 1, 1),
        'sleeves, hand and bent knee': (.678, .315, .737, .684),
        'legs, brogues, boats and discovery rock': (0, .624, 1, 1),
        'cattle, homes and fields': (0, .41, .225, .625),
        'ship': (.418, .202, .453, .29),
    },
}
HILL_MOVEMENT = {
    203: {
        'gull': (.48, .03, .733, .181),
        'mist': (0, .138, .27, .285),
        'light on water': (.238, .307, .67, .614),
    },
}
TALE_STILL = {
    204: {
        'Angus, Effie, ribbon and woman behind them': (0, 0, .352, 1),
        'older neighbour’s cap, hand, sleeve and lap': (.34, 0, .48, .599),
        'skirts on the left': (.34, .599, .459, .728),
        'neighbour’s shoes': (.359, .724, .42, .805),
        'Donald, his hands, shoes and nearest neighbour': (.578, 0, 1, 1),
        'man at the back and folded hands': (.531, 0, .61, .78),
        'tied bundle': (.496, .661, .565, .779),
        'edge of the bed': (.46, .295, .485, .333),
        'thatch and rafters': (.478, 0, .54, .175),
    },
}
TALE_MOVEMENT = {
    204: {
        'smoke': (.459, .403, .52, .723),
        'flames': (.436, .78, .495, .89),
        'embers': (.416, .902, .52, .973),
    },
}
SHORE_STILL = {
    205: {
        'distant neighbour, Father, Mother and bundles': (0, 0, .264, 1),
        'Grandfather and staff': (.19, .177, .29, .744),
        'three neighbours and cargo in the rowboat': (.275, .357, .372, .558),
        'rowboat bow and oars': (.36, .455, .418, .547),
        'smaller ship': (.335, .202, .39, .341),
        'larger ship': (.401, .13, .491, .35),
        'Angus, Effie and dog': (.494, 0, 1, 1),
        'Angus’s coat': (.474, .578, .536, .87),
        'shingle, feet and paws': (0, .718, 1, 1),
    },
}
SHORE_MOVEMENT = {
    205: {
        'gull': (.264, 0, .374, .16),
        'light on water': (.415, .395, .477, .569),
        'foam': (.297, .627, .466, .703),
    },
}
STRING_STILL = {
    206: {
        'all passengers, hands, string and rigging': (.303, 0, 1, 1),
        'rail, deck and shoes': (0, .578, 1, 1),
        'upper rail and lines': (.2, .379, .31, .588),
        'lower rail': (.094, .486, .22, .595),
        'top of the sky': (0, 0, .3, .045),
    },
}
STRING_MOVEMENT = {
    206: {
        'whale breath': (.08, .07, .135, .233),
        'crests': (.005, .262, .185, .348),
    },
}
VISITOR_STILL = {
    208: {
        'door, Donald, both families and blanket': (.148, 0, 1, 1),
        'upper stonework': (0, 0, .149, .38),
        'floor beneath the fire': (0, .956, .149, 1),
    },
}
VISITOR_MOVEMENT = {
    208: {
        'flames': (.006, .522, .062, .74),
        'light on stone': (.072, .512, .117, .736),
        'embers': (.002, .776, .074, .859),
    },
}
BROOK_STILL = {
    209: {
        'Mother, Effie, Angus, stone, hut and tools': (0, 0, .67, 1),
        'Father, hands, pole and near shoe': (.665, 0, .772, .591),
        'fox and ferns': (.897, .277, 1, .394),
        'far trees and bank': (.93, 0, 1, 1),
    },
}
BROOK_MOVEMENT = {
    209: {
        'leaves': (.773, 0, .917, .358),
        'falls': (.793, .544, .863, .635),
        'current': (.721, .695, .839, .996),
    },
}
AXE_STILL = {
    210: {
        'faces, bonnets and shoulders': (0, 0, .88, .482),
        'Lachlan, his sleeve and hand': (0, .48, .297, 1),
        'near elbow and roots': (0, .612, .347, 1),
        'axe head, stump and foreground': (0, .667, 1, 1),
        'Angus, hands, handle and shoe': (.413, .48, 1, 1),
        'upper edge of the blade': (.377, .643, 1, 1),
        'log house and snow': (.88, .201, 1, .484),
    },
}
AXE_MOVEMENT = {
    210: {
        'chimney smoke': (.88, 0, .989, .198),
        'brook beside Angus': (.348, .488, .412, .655),
        'brook beyond the tree': (.299, .519, .331, .618),
    },
}
TRADE_STILL = {
    211: {
        'Angus, bonnet, coat and shoes': (.164, 0, .279, 1),
        'butter and outstretched hand': (.278, .278, .348, .403),
        'folded edge of cloth': (.342, .278, .37, .403),
        'cod and supporting fingers': (.35, .318, .512, .421),
        'cod belly and lower hand': (.38, .411, .51, .456),
        'tail, palm and wrist': (.42, .448, .51, .476),
        'forearm and cuff': (.462, .455, .51, .524),
        'Landry, hat and waistcoat': (.476, 0, .611, 1),
        'Landry’s back': (.59, .205, .644, 1),
        'second fisher, curls and shoulders': (.785, 0, 1, 1),
        'second fisher’s shoulder': (.757, .205, .814, .27),
        'edge of the second fisher’s sleeve': (.746, .266, .814, .33),
        'hands, boat, oar, rope and herring': (.61, .325, 1, 1),
        'stones, seaweed and foreground': (0, .632, 1, 1),
        'headland and sky': (0, 0, 1, .116),
    },
}
TRADE_MOVEMENT = {
    211: {
        'foam near Angus': (.287, .411, .462, .598),
        'far wash': (.036, .183, .158, .343),
        'glints behind the butter': (.284, .133, .462, .274),
        'glints between the fishers': (.623, .136, .772, .294),
    },
}
QUESTION_STILL = {
    212: {
        'woman, hands, basket and rim': (0, 0, .18, 1),
        'sister and both homes': (.16, 0, .37, 1),
        'boy, hands, sleeves and legs': (.31, 0, .519, 1),
        'pointing hand, trees and clearing': (.48, 0, .698, .49),
        'splints, log and shoes': (0, .64, .606, 1),
        'Angus, bonnet, hands and brogues': (.691, 0, .814, 1),
        'Angus’s back and coat': (.664, .19, .721, .636),
        'canoe stem': (.79, .511, .827, 1),
        'canoe bow and stitching': (.813, .577, .858, 1),
        'canoe gunwales and thwarts': (.853, .617, 1, 1),
        'rocks and grass in front': (0, .708, 1, 1),
        'hills and distant shore': (.808, .178, 1, .476),
    },
}
QUESTION_MOVEMENT = {
    212: {
        'eagle': (.818, 0, .955, .175),
        'white water between rocks': (.515, .49, .657, .626),
        'brook mouth': (.61, .642, .7, .705),
        'glints on the lake': (.825, .476, 1, .622),
    },
}
PRICE_STILL = {
    214: {
        'far shore, trees and sky': (0, 0, .425, .290),
        'Angus, bonnet and raised knee': (.19, 0, .436, 1),
        'Angus’s shoulder': (.173, .35, .245, .59),
        'Angus’s sleeve, coat and knee': (.148, .462, .254, 1),
        'coat hem, hand, knife and brogue': (.125, .664, .388, 1),
        'canoe stem and stitching': (.124, .425, .159, .68),
        'canoe hull, thwart and gunwales': (0, .498, .157, .827),
        'shore below canoe in Look closer': (0, .821, .15, 1),
        'price gesture and basket': (.379, .15, .547, 1),
        'boy, hands and clothes': (.436, 0, .824, 1),
        'home, woman and splints': (.731, 0, 1, 1),
    },
}
PRICE_MOVEMENT = {
    214: {
        'otter': (0, .339, .164, .421),
        'light on lake': (0, .292, .181, .343),
        'ripples near canoe': (0, .423, .118, .49),
    },
}
MAKER_STILL = {
    'sA2': {
        'leaves, sky and far bank': (0, 0, .25, .25),
        'maker and far shoulder': (.195, 0, .527, 1),
        'rolled sleeve beside water': (.18, .35, .287, .677),
        'elbow by stones': (.16, .5, .27, .76),
        'shore, log and support': (0, .545, .26, 1),
        'hands and splitting strip': (.286, .147, .7, 1),
        'trees and wikuom': (.521, 0, .75, .364),
        'loose splints and stones': (.622, .345, .89, 1),
        'girl and wrap': (.737, 0, 1, 1),
    },
}
MAKER_MOVEMENT = {
    'sA2': {
        'far water': (0, .253, .195, .352),
        'middle water': (0, .354, .18, .419),
        'near ripples': (0, .421, .171, .54),
    },
}
LONG_STILL = {
    213: {
        'cloth, Lachlan and first trestle': (0, 0, .32, 1),
        'house, stumps, garden and shavings': (.32, .104, .50, 1),
        'Angus, both wrists and plane': (.50, 0, .83, 1),
        'forearm and cuff': (.83, .41, .91, 1),
        'hand over toe of plane': (.83, .55, 1, 1),
        'full board and tools': (0, .55, 1, 1),
    },
}
LONG_MOVEMENT = {
    213: {
        'chimney smoke': (.32, 0, .46, .104),
        'falling leaf': (.83, .05, .96, .41),
        'chickadee': (.91, .42, .99, .55),
    },
}
DANCE_STILL = {
    216: {
        'fiddler and bow hand': (0, 0, .175, 1),
        'fiddle, bow and fingers on the strings': (.09, 0, .31, .405),
        'fiddler’s knee and stool': (.11, .685, .215, .99),
        'older dancer, clapping neighbour and Angus': (.30, 0, .65, 1),
        'both dancers’ shoes': (.30, .75, .71, 1),
        'Angus’s arm and the seated man’s hands': (.65, .23, .79, .66),
        'two neighbours, Effie, board and folded cloth': (.77, 0, 1, 1),
        'Effie and her bedding': (.74, .62, 1, 1),
    },
}
DANCE_MOVEMENT = {
    216: {
        'lantern on the wall': (.658, 0, .766, .225),
        'hearth': (.178, .41, .30, .68),
        'light on bare floorboards': (.216, .795, .273, 1),
    },
}
WEDDING_STILL = {
    217: {
        'fiddler, hands, bow and fiddle': (0, 0, .22, 1),
        'Angus, the guest in green and the handshake': (.20, 0, .56, 1),
        'Kate, the wool and thread': (.51, 0, .778, 1),
        'Kate’s sleeve beside the hearth': (.77, .61, .80, .76),
        'girl on the bench': (.885, 0, 1, 1),
        'girl’s skirt and shoes': (.84, .61, 1, 1),
        'window, decorations and kettle hook': (0, 0, 1, .38),
    },
}
WEDDING_MOVEMENT = {
    217: {
        'flames and sparks': (.78, .39, .88, .55),
        'coals under the log': (.79, .56, .88, .60),
        'reflection on the floor': (.78, .79, .83, 1),
    },
}
HOUSE_STILL = {
    218: {
        'spinning wheel, treadle, thread and brogues': (0, .235, .26, 1),
        'Kate, hands, wool and clothing': (.16, 0, .457, 1),
        'Angus, both hands, wet cloth, coat and bonnet': (.569, 0, 1, 1),
        'pot and chain': (.46, 0, .543, .344),
        'hearth stones': (.45, .43, .57, .61),
        'drop spindle, Gaelic Bible and board': (0, .81, 1, 1),
        'edge of the board beside the reflection': (.527, .57, 1, 1),
    },
}
HOUSE_MOVEMENT = {
    218: {
        'snow behind the glass': (.055, 0, .15, .23),
        'flames and sparks': (.48, .28, .566, .42),
        'reflection on the floor': (.46, .62, .525, .8),
    },
}
DUSK_STILL = {
    219: {
        'child in green, hands and stockings': (0, 0, .18, 1),
        'braid, cheek and shoulders of the child facing Kate': (.045, .362, .28, 1),
        'Kate’s face, hair and ribbon': (.28, 0, .5, 1),
        'Kate’s open palm, resting hand and apron': (.25, .27, .53, 1),
        'Angus’s face and curls': (.59, 0, .695, .32),
        'Angus, his hands and waistcoat': (.49, .29, .76, 1),
        'bench, coat, bonnet, linen cap and brogues': (0, .5, 1, 1),
    },
}
DUSK_MOVEMENT = {
    219: {
        'barred owl in flight': (.73, 0, 1, .29),
        'chimney smoke': (.18, 0, .26, .15),
        'light in the window': (.2, .29, .225, .35),
    },
}
FIELD_STILL = {
    220: {
        'Angus’s bonnet, face and wool coat': (0, 0, .423, .56),
        'Angus’s sleeves, hands, potato and brogue': (0, .49, .45, 1),
        'Kate’s cap, face, hair and shoulders': (.584, 0, .745, .39),
        'Kate’s hands, apron, hem, shoes and wilted stem': (.576, .375, .825, .87),
        'soil, plants and newly dug potatoes': (0, .4, 1, 1),
    },
}
FIELD_MOVEMENT = {
    220: {
        'birds above the field': (.75, 0, .93, .16),
        'chimney smoke': (.938, .146, .994, .184),
        'mist over the hills': (.43, .25, .574, .375),
    },
}
MEAL_STILL = {
    222: {
        'visitor’s face, hair and coat': (.17, 0, .40, 1),
        'hair alongside the lower window': (.155, .10, .2, .35),
        'hair and shoulder below the glass': (.105, .28, .2, .43),
        'coat beside the window': (0, .32, .2, 1),
        'both hands and both tied parcels': (0, .58, .46, 1),
        'Kate’s linen cap, face, sleeves and apron': (.36, 0, .637, 1),
        'Kate’s hands, scoop and oatmeal': (.39, .482, .67, 1),
        'right edge of Kate’s sleeve': (.62, .38, .646, .62),
        'Angus’s forehead, nose and chin': (.742, 0, .8, .32),
        'Angus’s bonnet, face and coat': (.76, 0, 1, 1),
        'hands, bag and barrel': (.29, .5, .84, 1),
        'child’s hair, face and sleeves': (.75, .43, 1, 1),
        'pot handle and chain': (.686, 0, .736, .317),
    },
}
MEAL_MOVEMENT = {
    222: {
        'snow beyond the window': (.035, 0, .165, .31),
        'flames beneath the pot': (.655, .348, .754, .47),
        'firelight on stone': (.636, .145, .68, .34),
    },
}
FAREWELL_STILL = {
    223: {
        'log wall, board and shoes': (0, 0, .22, 1),
        'Angus’s bonnet, hair, face, coat and hands': (.15, 0, .43, 1),
        'Kate’s cap, hair, face, hands and apron': (.37, 0, .59, 1),
        'girl’s head, braid, ribbon, raised hand and dress': (.55, .23, .7, 1),
        'young man’s cap, hair and face': (.69, .21, .75, .33),
        'coat, hands, tied bundle, trousers and shoes': (.68, .31, .78, .86),
        'neighbour leaning over the sacks': (.785, .26, .91, .67),
        'neighbour looking back': (.903, .225, .96, .41),
        'cart, sacks, both neighbours’ hands and wheels': (.81, .33, 1, .69),
        'hare below its ears': (.85, .80, .96, .95),
    },
}
FAREWELL_MOVEMENT = {
    223: {
        'birds above the ridge': (.67, 0, 1, .16),
        'low cloud on the hills': (.75, .175, .91, .26),
        'hare’s ears': (.86, .705, .915, .795),
    },
}
PETITION_STILL = {
    224: {
        'three listeners on the left': (0, 0, .21, .50),
        'neighbour and listeners behind him, including the woman in a linen cap': (.10, 0, .68, .45),
        'neighbour’s coat, both hands, pen, paper and the gathered shoe': (.10, .45, .56, 1),
        'folded hands, bench, Angus’s sleeves, hands and knees': (.55, .31, 1, 1),
        'Angus’s bonnet, face and both listeners on the right': (.725, 0, 1, .47),
        'candle holder and ink bottle': (0, .635, .15, .92),
    },
}
PETITION_MOVEMENT = {
    224: {
        'flame on the desk': (.04, .50, .075, .63),
        'flame by the window': (.70, .155, .725, .207),
        'reflection on the desk': (.015, .925, .10, 1),
    },
}
REFUSAL_STILL = {
    225: {
        'road, doorway, Angus’s face, bonnet, coat and pockets': (0, 0, .448, 1),
        'three listeners behind Angus': (.335, .114, .465, .54),
        'woman in a linen cap, seated neighbours, hands and brogue': (.44, .15, .70, 1),
        'man at the window, neighbour’s face and listeners at the right': (.59, 0, 1, .54),
        'neighbour’s coat and both hands': (.69, .41, .92, .795),
        'paper, pen and ink bottle': (.73, .74, .903, .875),
        'candle holder': (.913, .67, 1, .846),
    },
}
REFUSAL_MOVEMENT = {
    225: {
        'flame on the desk': (.93, .56, .96, .66),
        'flame on the wall': (.448, .065, .47, .114),
        'reflection on the desk': (.903, .846, .99, .92),
    },
}
SPEAKING_STILL = {
    226: {
        'Angus’s face, bonnet, hands, coat and legs': (.578, 0, .854, 1),
        'older listener, hands and stick, man behind him': (.807, .185, 1, 1),
        'foreground neighbour’s head and shoulders': (0, 0, .194, 1),
        'men at the back and the shoulder above the desk': (.12, .195, .32, .64),
        'woman in the cap and people beside her': (.305, .217, .538, .92),
        'listener at the window': (.467, .152, .54, .355),
        'hands, bench and legs of the bearded man': (.408, .432, .602, 1),
        'wax, brass holder and ink bottle': (.193, .727, .297, 1),
    },
}
SPEAKING_MOVEMENT = {
    226: {
        'flame on the desk': (.205, .64, .24, .724),
        'flame on the wall': (.255, .079, .276, .135),
        'reflection on the desk': (.297, .93, .355, 1),
    },
}
NIGHT_STILL = {
    227: {
        'Angus from his bonnet to his brogues': (.57, 0, .766, 1),
        'eyes, mouth and hair': (.615, .05, .704, .203),
        'both hands in the coat pockets': (.58, .389, .75, .51),
        'laces and shoes': (.61, .816, .702, .98),
        'lantern ring and roof': (.411, .631, .465, .752),
        'candle and lantern base': (.411, .832, .462, .9),
        'moon': (.235, .036, .304, .14),
        'lake below the moon': (.165, .418, .275, .519),
    },
}
NIGHT_MOVEMENT = {
    227: {
        'flame behind glass': (.428, .765, .451, .83),
        'lantern light on the road': (.46, .843, .554, .94),
        'wisp of cloud': (.14, .142, .315, .246),
        'spruce tips': (.035, 0, .164, .146),
        'star beside the spruce': (.163, .061, .178, .096),
        'star above the moon': (.319, .009, .334, .043),
    },
}
FAMILY_STILL = {
    240: {
        'Kate and Angus, the seat and log house': (.521, 0, 1, 1),
        'Kate’s cap, eyes and mouth': (.698, .018, .85, .363),
        'Kate’s hands and the closed book': (.711, .552, .906, .849),
        'Angus’s face and silver hair': (.566, .046, .671, .28),
        'Angus’s sleeve, hand and knee': (.49, .381, .692, .652),
        'trousers, stockings and brogues': (.415, .67, .606, 1),
        'child in blue, running ahead': (.04, .268, .169, .697),
        'feet on the path': (.1, .682, .181, .851),
        'braid, red ribbon and face turned back to Kate': (.188, .189, .281, .521),
        'green dress, hand and feet': (.187, .41, .365, 1),
        'sheep': (.37, .51, .46, .659),
    },
}
FAMILY_MOVEMENT = {
    240: {
        'gull in open sky': (.353, 0, .513, .243),
        'lake between wooded slopes': (.293, .31, .425, .397),
        'grass left of the path': (0, .698, .092, .95),
    },
}
LETTER_STILL = {
    241: {
        'Angus, bonnet, coat, hands, pen and ink bottle': (0, 0, .628, 1),
        'earlier draft': (.30, .95, .654, 1),
        'lamp base': (.66, .53, .73, .75),
        'brogues on the wall': (.74, .05, .84, .56),
    },
}
LETTER_MOVEMENT = {
    241: {
        'lamp flame': (.646, .33, .73, .53),
        'light on the table': (.641, .75, .743, .985),
        'sparks': (.925, .226, .995, .434),
        'hearth flame': (.923, .434, .997, .59),
        'embers': (.923, .594, 1, .69),
        'firelight on the stone': (.855, .35, .923, .641),
    },
}
BACK_LAND_STILL = {
    242: {
        'Angus seated on the stone': (0, 0, .386, 1),
        'hair, eyes and mouth': (.177, .008, .29, .252),
        'hand on his knee': (.197, .47, .273, .673),
        'other hand and walking stick down to the ground': (.325, .302, .432, .959),
        'coat, knee and seat': (.06, .218, .314, .823),
        'brogues': (.232, .808, .412, .995),
        'log house, barn and red fox': (.66, .39, 1, .831),
        'fox from tail to nose': (.79, .634, .916, .809),
    },
}
BACK_LAND_MOVEMENT = {
    242: {
        'birds over the lake': (.386, .072, .688, .232),
        'cloud': (.685, 0, .939, .134),
        'grass tips': (.437, .677, .621, .845),
    },
}
STRAIT_STILL = {
    245: {
        'Angus, his bonnet and his hands on the sack': (.174, .268, .42, 1),
        'the youth turning towards the ship with his bundle': (.369, .208, .474, .87),
        'Kate, her hands, the spindle and blanket': (.454, 0, .791, 1),
        'the girl, braid, hand and strap': (.751, 0, 1, 1),
        'near boat and brogues': (0, .56, .17, 1),
        'ship offshore': (.036, .255, .119, .44),
    },
}
STRAIT_MOVEMENT = {
    245: {
        'eagle in open sky': (.015, .005, .211, .244),
        'light on the water': (0, .44, .174, .56),
    },
}
BOSTON_STILL = {
    246: {
        'brogues hanging on the wall': (.01, .08, .1, .61),
        'Kate’s face and gathered cap': (.092, .09, .331, .67),
        'Angus’s bonnet, eyes and mouth': (.246, 0, .45, .41),
        'Kate’s hand on Lachlan’s sleeve': (.419, .668, .59, 1),
        'Lachlan’s face, bundle and grip': (.461, 0, .79, .82),
        'family, clothing and doorway': (0, 0, .81, 1),
    },
}
BOSTON_MOVEMENT = {
    246: {
        'leaves falling beyond the door': (.835, 0, 1, .56),
        'shade on the path and grass': (.814, .56, 1, 1),
    },
}
WOODS_STILL = {
    247: {
        'distant worker, hands and axe': (.058, .235, .14, .37),
        'Angus’s bonnet, eyes and mouth': (.202, .025, .272, .16),
        'Angus’s jaw and collar': (.216, .16, .276, .216),
        'Angus’s coat and mitten': (.237, .184, .32, .63),
        'branch in Angus’s hand': (.32, .442, .41, .665),
        'both brogues and lower legs': (.166, .636, .409, .966),
        'tips of the branch': (.409, .57, .62, .834),
        'both brothers’ faces and hats': (.736, .04, 1, .46),
        'sleeves, hands, cord and timber': (.64, .302, 1, 1),
    },
}
WOODS_MOVEMENT = {
    247: {
        'chickadee on the stump': (0, .602, .078, .759),
        'snow above the distant worker': (0, 0, .154, .228),
        'snow behind Angus': (.155, 0, .231, .495),
        'snow in the pines': (.279, 0, .526, .419),
        'smoke above the roof': (.526, 0, .624, .261),
        'snow beyond the roof': (.624, 0, .736, .223),
        'snow beside the path': (.414, .392, .634, .566),
    },
}
LAST_BOARD_STILL = {
    248: {
        'children and their sleeves': (0, .335, .215, 1),
        'brogues by the hearth': (.079, .242, .165, .345),
        'Lachlan’s head and coat': (.174, 0, .407, .76),
        'Lachlan’s fingers on the board': (.301, .742, .419, .9),
        'Angus, Kate and the woman in green': (.517, 0, 1, .708),
        'forearms on the near side and the wool between the workers': (.633, .648, 1, 1),
        'the turn of the cloth beside Lachlan': (.408, .678, .598, .806),
    }
}
LAST_BOARD_MOVEMENT = {
    248: {
        'hearth': (0, .084, .058, .286),
        'candle in the lantern': (.411, .042, .515, .258),
        'light on the board beside the children': (.231, .781, .295, .935),
        'light on the board below the turn of the wool': (.438, .905, .533, 1),
    }
}
DISTRICT_STILL = {
    502: {
        'Mary’s face, hat and coat': (.286, 0, .43, .48),
        'hands, nursing bag and skirt': (.237, .452, .432, .84),
        'button boots, road and puddles': (0, .795, .49, 1),
        'Mother, gate and house': (.46, 0, 1, 1),
    }
}
DISTRICT_MOVEMENT = {
    502: {
        'gull in open sky': (.138, 0, .265, .187),
        'cloud': (0, 0, .138, .187),
        'distant bird': (0, .187, .246, .264),
        'sunlight on the water': (0, .343, .182, .384),
        'wave crests': (0, .384, .182, .455),
    }
}
ANTIGONISH_STILL = {
    503: {
        'the reader, his paper, cap, coat and boots': (0, .249, .215, 1),
        'Matron Sadie MacIsaac, her hat and coat': (.249, 0, .525, 1),
        'Mary, her hat, hair, face and clothes': (.605, 0, 1, 1),
        'Mary’s hand and sleeve': (.415, .70, .875, 1),
    }
}
ANTIGONISH_MOVEMENT = {
    503: {
        'upper bird': (0, 0, .228, .10),
        'lower bird': (0, .10, .228, .17),
        'cloud above the trees': (0, .17, .228, .244),
    }
}
STATION_STILL = {
    505: {
        'Mary, hand, bag, Mother, band, bench, crowd and station': (.477, 0, 1, 1),
        'matron, book, soldier, sandwich basket and crowd by the train': (0, .26, .477, 1),
    }
}
STATION_MOVEMENT = {
    505: {
        'smoke above the locomotive': (.074, 0, .271, .232),
        'bird in open sky': (.265, 0, .477, .13),
        'cloud over the train': (.265, .13, .477, .26),
    }
}
JOHN_STILL = {
    506: {
        'hat and brim': (0, 0, .37, 1),
        'letter, envelope and table': (.37, .30, 1, 1),
    }
}
JOHN_MOVEMENT = {
    506: {
        'dust above the letter': (.37, 0, .545, .25),
        'dust above the envelope': (.545, 0, .75, .30),
    }
}
MARKET_STILL = {
    507: {
        'left roofline': (0, .11, .012, .22),
        'people on the street': (0, .22, .20, 1),
        'Mary, sellers and customers': (.20, 0, 1, .60),
        'hands, coins, baskets and goods': (.20, .60, 1, 1),
    }
}
MARKET_MOVEMENT = {
    507: {
        'cloud': (.02, 0, .18, .132),
        'gull': (.012, .132, .20, .22),
    }
}
MISSINABIE_STILL = {
    508: {
        'Mary and the older nurse': (0, 0, .48, 1),
        'matron and book': (.48, 0, .62, 1),
        'soldier and cap': (.62, 0, .77, 1),
        'horizon': (.77, .28, 1, .32),
        'rail and deck': (.77, .47, 1, 1),
        'rail beside the sleeve': (.77, .40, .79, .47),
    }
}
MISSINABIE_MOVEMENT = {
    508: {
        'cloud': (.77, 0, 1, .165),
        'gull': (.77, .165, 1, .28),
        'waves': (.79, .32, 1, .47),
    }
}
LONDON_STILL = {
    509: {
        'nurses, veils, hands, book and aprons': (.28, .20, .66, 1),
        'tops of the veils': (.28, 0, .626, .20),
        'driver, horse, harness, shafts and cart': (.66, .20, 1, .57),
        'Mary’s hand and the threshold': (.65, .57, .68, 1),
        'blackbird and ledge': (0, .628, .166, 1),
        'open door': (.87, 0, 1, 1),
    }
}
LONDON_MOVEMENT = {
    509: {
        'rain on the left': (.04, 0, .28, .628),
        'rain above the horse': (.626, 0, .87, .20),
        'ripples near the ledge': (.166, .634, .28, .925),
        'ripples near the step': (.68, .57, .86, .86),
    }
}
BRAMSHOTT_STILL = {
    510: {
        'Mary, veil, pencil, chart and far beds': (.698, 0, 1, 1),
        'hands, papers, bedding, floor and apron': (0, .48, 1, 1),
        'soldier with the letter': (0, .355, .25, 1),
        'men resting, drinking and reading': (.25, .307, .661, 1),
        'rafters and flue': (.34, 0, .698, .39),
    }
}
BRAMSHOTT_MOVEMENT = {
    510: {
        'drops on the left pane': (.055, .11, .122, .345),
        'drops on the right pane': (.13, .15, .20, .355),
        'drops on the next window': (.30, .11, .335, .30),
        'coals in the stove': (.663, .405, .698, .48),
    }
}
BEDSIDE_STILL = {
    511: {
        'Mary, veil, chair and the far bed': (0, 0, .45, 1),
        'two men resting, pillows and bed rails': (.29, .35, .54, 1),
        'John, cloth, bedding, both hands and sleeves': (0, .39, 1, 1),
        'lamp, jug, bowl and cabinet': (.827, .31, 1, 1),
        'chart and wall': (.57, 0, .74, .39),
        'pane for the Witley Camp glint, hidden in Look closer': (.855, 0, .916, .29),
    }
}
BEDSIDE_MOVEMENT = {
    511: {
        'drops beside the moon': (.456, .024, .57, .345),
        'drops on the right window near the chart': (.75, .055, .838, .301),
        'drops on the last pane above the lamp': (.92, .005, .96, .27),
    }
}
WITLEY_STILL = {
    'sM1': {
        'Émile, John, chevrons, hands, puttees, boots and gate': (0, 0, .514, 1),
        'Mary, cloak, veil and tree': (.514, 0, .755, 1),
        'drill, huts and windows': (.69, .17, 1, .635),
        'edge of the cloak and muddy lane': (.69, .63, .81, 1),
    }
}
WITLEY_MOVEMENT = {
    'sM1': {
        'birds and cloud above the huts': (.752, 0, .976, .128),
        'raindrops and rings in the puddle': (.812, .65, 1, 1),
    }
}
JOHNS_QUESTION_STILL = {
    512: {
        'lamp, jug and left side of John': (0, 0, .30, 1),
        'John, rail, pillows and striped shirt': (0, .196, .454, 1),
        'John’s hand, blanket, Mary’s apron and sleeves': (0, .44, 1, 1),
        'man in the next bed and the bedding': (.56, .31, .70, 1),
        'Mary, veil and chair': (.685, 0, 1, 1),
    }
}
JOHNS_QUESTION_MOVEMENT = {
    512: {
        'drops to the left of the moon': (.306, 0, .402, .18),
        'cloud across the moon': (.41, 0, .45, .2),
        'drops beside John’s headboard': (.454, .02, .525, .43),
        'drops in the far window': (.616, 0, .685, .295),
    }
}
TEN_MINUTES_STILL = {
    513: {
        'speaking man, hands, rows of beds': (0.06025, 0.0, 0.34243, 1.0),
        'sleeping man and pillow': (0.33471, 0.30408, 0.46807, 0.66502),
        'Mary': (0.46498, 0.08158, 0.65036, 1.0),
        'hand and sleeve': (0.31411, 0.63659, 0.52626, 0.99876),
        'mug and chart': (0.65088, 0.0, 0.73069, 0.70334),
        'young man and blanket': (0.66941, 0.23486, 1.0, 1.0),
        'hair': (0.8069, 0.15328, 0.91967, 0.23486),
    }
}
TEN_MINUTES_MOVEMENT = {
    513: {
        'grille': (0.01802, 0.38813, 0.04583, 0.45859),
        'floor': (0.0139, 0.56984, 0.04892, 0.70457),
        'far panes': (0.34912, 0.16564, 0.39135, 0.29419),
        'near glass': (0.74974, 0.01236, 0.8033, 0.20396),
        'upper panes': (0.81411, 0.0, 0.90937, 0.14586),
        'last panes': (0.92482, 0.0, 0.99794, 0.21508),
    }
}
NEWS_STILL = {
    514: {
        'nurses, hands, paper, threshold and lane': (0.0, 0.0, 0.60762, 1.0),
        'cap and face': (0.60762, 0.0, 0.71267, 0.27812),
        'soldier, hands and boots': (0.60762, 0.26947, 0.74717, 1.0),
        'huts and lane': (0.74768, 0.2225, 0.99949, 0.75278),
    }
}
NEWS_MOVEMENT = {
    514: {
        'bird': (0.74717, 0.0, 0.9897, 0.20519),
        'clouds': (0.71576, 0.0, 0.93151, 0.20519),
        'puddles': (0.75438, 0.7602, 0.99691, 0.94808),
    }
}
EVERY_NAME_STILL = {
    515: {
        'Mary, veil, hair, apron': (0.0, 0.0, 0.50824, 1.0),
        'finger, hand, sleeve and lower folds': (0.0, 0.25958, 1.0, 1.0),
        'top edge of the paper': (0.48919, 0.18541, 0.72606, 0.2707),
    }
}
EVERY_NAME_MOVEMENT = {
    515: {
        'wood': (0.51545, 0.00494, 0.73635, 0.18171),
        'sill': (0.71936, 0.09642, 0.95984, 0.25464),
    }
}
GAELIC_LETTER_STILL = {
    516: {
        'Mary, her veil, both hands and pen': (0.33986, 0.0, 1.0, 1.0),
        'inkwell, writing and both strokes': (0.06952, 0.48331, 0.47631, 0.77132),
        'lower edge of the letter': (0.15448, 0.77132, 0.54068, 1.0),
        'window where the clue appears in the story': (0.2585, 0.0, 0.33471, 0.38443),
    },
    'sM2': {
        'veil, window and right page': (0.43666, 0.0, 1.0, 1.0),
        'open pages, crease, cover and print': (0.18023, 0.29913, 0.72091, 1.0),
        'bent corner and binding': (0.0, 0.43881, 0.21112, 1.0),
    },
}
GAELIC_LETTER_MOVEMENT = {
    516: {
        'lamplight': (0.0, 0.0, 0.15705, 0.23239),
        'dust and light beside the shade': (0.0, 0.23239, 0.25129, 0.48084),
        'dust above the sill': (0.15499, 0.0, 0.25077, 0.24104),
        'reflection on the wood': (0.0, 0.76143, 0.10968, 1.0),
    },
    'sM2': {
        'brass lamp': (0.0, 0.0, 0.14933, 0.26947),
        'dust above the book': (0.1483, 0.0, 0.43151, 0.27689),
        'reflection on the wood': (0.0, 0.26947, 0.17405, 0.42522),
    },
}
VOTE_STILL = {
    517: {
        'Mary, her veil, both hands and folded linen': (0.42276, 0.0, 0.62358, 1.0),
        'colleague with both hands, veil, cases and linen': (0.67147, 0.0, 1.0, 1.0),
        'bed rails': (0.0, 0.35105, 0.28888, 0.38566),
        'both stripped beds': (0.0, 0.38319, 0.42173, 1.0),
    },
    518: {
        'telegram, folds and strips': (0.0, 0.43387, 0.42173, 1.0),
        'newspaper, folds and headline': (0.38517, 0.0, 1.0, 1.0),
    },
}
VOTE_MOVEMENT = {
    517: {
        'window light': (0.04634, 0.0, 0.2034, 0.33993),
        'dust': (0.20546, 0.01483, 0.4207, 0.36588),
        'reflection on the floor': (0.62461, 0.44623, 0.66941, 0.70457),
    },
    518: {
        'cool reflection': (0.0, 0.0, 0.12204, 0.36094),
        'dust above the table': (0.12152, 0.0, 0.19001, 0.40791),
        'sunlit wood': (0.1895, 0.0, 0.38208, 0.40791),
    },
}
BOOTS_STILL = {
    519: {
        'soldier, cap, hands and uniform': (0.15757, 0.0, 0.35221, 1.0),
        'puttees and boots': (0.20803, 0.66378, 0.37796, 1.0),
        'Mary, veil, cloak, apron and boots': (0.54016, 0.0, 0.74305, 1.0),
        'kit, folded Red Ensign and door': (0.78785, 0.59333, 1.0, 1.0),
        'threshold': (0.0, 0.8937, 1.0, 1.0),
    },
    521: {
        'nearest tent and ropes': (0.0, 0.0, 0.33162, 1.0),
        'tents, pickets, glow and boards': (0.0, 0.61434, 1.0, 1.0),
        'far tents and path': (0.88054, 0.0, 1.0, 1.0),
    },
}
BOOTS_MOVEMENT = {
    519: {
        'snow on the left': (0.07673, 0.0, 0.15654, 0.63782),
        'snow between figures': (0.35582, 0.0, 0.53913, 0.66749),
        'snow by the shelter': (0.74665, 0.0, 0.95881, 0.58714),
        'ripples in the mud': (0.38105, 0.77627, 0.52626, 0.89122),
    },
    521: {
        'light over the near tents': (0.33471, 0.0, 0.6102, 0.60569),
        'light over the far tents': (0.6102, 0.0, 0.87848, 0.60569),
    },
}
FRANK_STILL = {
    522: {
        'speaker': (0.0, 0.15575, 0.2276, 1.0),
        'Frank': (0.34604, 0.14462, 0.60041, 1.0),
        'Mary with book': (0.60762, 0.0, 0.8414, 1.0),
        'man at rest': (0.8414, 0.36588, 1.0, 1.0),
        'bedding and hands': (0.0, 0.39431, 1.0, 1.0),
    },
    523: {
        'laughing man, hands and pillow': (0.0, 0.2979, 0.29918, 1.0),
        'hair and eyes': (0.07878, 0.16193, 0.17714, 0.37948),
        'pillow corner': (0.20082, 0.24351, 0.30227, 0.36465),
        'Frank': (0.35582, 0.0, 0.69001, 1.0),
        'Mary and veil': (0.69001, 0.0, 0.92688, 1.0),
        'lap and book': (0.55973, 0.66131, 1.0, 1.0),
        'all linen': (0.0, 0.35476, 1.0, 1.0),
    },
}
FRANK_MOVEMENT = {
    522: {
        'left window': (0.22966, 0.0, 0.34192, 0.37454),
        'dust': (0.32853, 0.0, 0.60144, 0.14215),
        'right window': (0.86921, 0.0, 1.0, 0.35352),
    },
    523: {
        'left wall': (0.0, 0.0, 0.05252, 0.2843),
        'dust by window': (0.12204, 0.0, 0.19516, 0.14957),
        'window': (0.1828, 0.0, 0.33986, 0.23115),
        'dust at right': (0.93203, 0.0, 1.0, 0.24227),
    },
}
HOME_STILL = {
    524: {
        'Frank and headboard': (0.29712, 0.0, 0.60762, 1.0),
        'Mary and book': (0.60762, 0.0, 1.0, 1.0),
        'beds, sleeves and hands': (0.0, 0.32262, 1.0, 1.0),
    },
    542: {
        'Mary and veil': (0.0, 0.0, 0.35118, 1.0),
        'Frank and pillow': (0.52214, 0.0, 1.0, 1.0),
        'arms, hands, bedding and label': (0.0, 0.58962, 1.0, 1.0),
    },
}
HOME_MOVEMENT = {
    524: {
        'window': (0.04068, 0.08158, 0.12873, 0.28925),
        'jamb': (0.16117, 0.10878, 0.20031, 0.30902),
        'dust': (0.20443, 0.0445, 0.29197, 0.28183),
    },
    542: {
        'window': (0.4068, 0.05686, 0.49485, 0.267),
        'sill': (0.36766, 0.32015, 0.44181, 0.42151),
        'dust': (0.3723, 0.41904, 0.50669, 0.56489),
    },
}
# Include the top row of sky and the cloud edge sampled when resizing the recording.
ARMISTICE_STILL = {
    525: {
        'crowd, hands, clothes and both soldiers': (0.0, 0.16564, 1.0, 1.0),
        'both nurses, faces, aprons and veils': (0.0, 0.0, 0.40577, 1.0),
        'wave and both service caps': (0.7312, 0.0, 1.0, 1.0),
        'middle pennants': (0.41864, 0.12237, 0.6174, 0.17923),
    },
}
ARMISTICE_MOVEMENT = {
    525: {
        'flight': (0.41452, 0.0, 0.63337, 0.1063),
        'cloud': (0.63388, 0.0, 0.72709, 0.08158),
    },
}
CAMIERS_HOME_STILL = {
    526: {
        'both nurses, faces, veils, duties and clothing': (0.54325, 0.0, 1.0, 1.0),
        'paper, fingers, linen and huts': (0.0, 0.37083, 1.0, 1.0),
        'open door and beds': (0.0, 0.0, 0.18847, 1.0),
    },
    527: {
        'Mother, Mary, John, all hands, clothing, bag, basket and cane': (0.0, 0.0, 0.76313, 1.0),
        'fence and lower foreground': (0.0, 0.44252, 1.0, 1.0),
        'distant shoreline': (0.76313, 0.32262, 1.0, 0.36218),
    },
}
CAMIERS_HOME_MOVEMENT = {
    526: {
        'Herring gull': (0.19516, 0.00742, 0.39186, 0.37083),
        'flock': (0.39907, 0.04574, 0.53502, 0.17923),
        'cloud': (0.38774, 0.16811, 0.54222, 0.31644),
    },
    527: {
        'Herring gull': (0.76365, 0.0, 0.91298, 0.32138),
        'flock': (0.90834, 0.16934, 1.0, 0.2707),
        'cloud': (0.90989, 0.00989, 1.0, 0.16316),
        'water': (0.77703, 0.36588, 0.95984, 0.44005),
    },
}
ROAD_STILL = {
    528: {
        'Mary’s face, veil and collar': (0.29042, 0.0, 0.52163, 0.39926),
        'car, wheel, hand and bag': (0.0, 0.0, 0.41452, 1.0),
        'child, hair and clothing': (0.5999, 0.15451, 0.75335, 1.0),
        'hands, wrists and everything below': (0.0, 0.52534, 1.0, 1.0),
        'church and trees': (0.90937, 0.0, 1.0, 1.0),
    },
    535: {
        'Mary, veil, bag, car and wheels': (0.5448, 0.0, 1.0, 1.0),
        'child’s face and hair': (0.3723, 0.19654, 0.45211, 0.39061),
        'hands, clothing, road and shoes': (0.0, 0.32015, 1.0, 1.0),
        'church and porch': (0.0, 0.0, 0.207, 1.0),
    },
}
ROAD_MOVEMENT = {
    528: {
        'flock': (0.52729, 0.00742, 0.90937, 0.13968),
        'cloud': (0.75798, 0.14833, 0.89392, 0.31644),
        'sea': (0.43718, 0.46724, 0.59475, 0.52163),
    },
    535: {
        'flock': (0.20546, 0.0, 0.54377, 0.10136),
        'cloud': (0.23635, 0.09023, 0.39495, 0.16193),
        'sea': (0.45417, 0.24104, 0.53605, 0.29543),
    },
}
BOSTON_STATES_STILL = {
    529: {
        'porter and Mary from cap down, hospital and door': (0.29918, 0.0, 1.0, 1.0),
        'hands, cane, rail, cars and street': (0.0, 0.31644, 1.0, 1.0),
        'roofs and chimneys': (0.0, 0.23609, 0.09938, 1.0),
    },
}
BOSTON_STATES_MOVEMENT = {
    529: {
        'flock': (0.00206, 0.01607, 0.28733, 0.11496),
        'upper cloud': (0.0, 0.10136, 0.16787, 0.18541),
        'middle cloud': (0.10247, 0.14339, 0.293, 0.22991),
        'low cloud': (0.10093, 0.22126, 0.28579, 0.30037),
    },
}
PORT_HOOD_WEATHER_STILL = {
    530: {
        'umbrella, head, hands and coat': (0.4783728, 0.0, 0.7440783, 0.4857849),
        'arms, bag and skirt': (0.5813594, 0.3016069, 0.73069, 1.0),
        'boots, hem, bag and reflections': (0.5664264, 0.5475896, 0.7955716, 1.0),
        'church': (0.2662204, 0.2002472, 0.3594233, 0.5117429),
        'lamplit window': (0.0, 0.0, 0.1416066, 0.6749073),
        'reflection below the house': (0.1266735, 0.6946848, 0.1735324, 1.0),
        'reflection below the small window': (0.2301751, 0.7045735, 0.2492276, 1.0),
    },
    534: {
        'hat, hair, face and shoulders': (0.1678682, 0.0098888, 0.3898043, 1.0),
        'both gloves, sleeves and quilt': (0.061792, 0.381953, 0.5365602, 1.0),
        'church': (0.7852729, 0.1025958, 0.9376931, 0.5166873),
        'door': (0.0, 0.0, 0.0427394, 1.0),
    },
}
PORT_HOOD_WEATHER_MOVEMENT = {
    530: {
        'rain over spruce': (0.3625129, 0.0148331, 0.4773429, 0.4857849),
        'rain over water': (0.7564367, 0.0, 1.0, 0.3794808),
        'ripples': (0.1735324, 0.7651422, 0.3738414, 0.9653894),
        'crests': (0.7528321, 0.4499382, 0.9351184, 0.538937),
    },
    534: {
        'tree at left': (0.0473738, 0.0, 0.1632338, 0.3695921),
        'snow behind Mary': (0.3975283, 0.0, 0.5468589, 0.3770087),
        'snow over the lane': (0.5406797, 0.0, 0.7780639, 0.9653894),
        'snow by church': (0.9433574, 0.0, 1.0, 0.6081582),
        'winter crests': (0.554068, 0.3238566, 0.7548919, 0.4412855),
        'wisp': (0.5973223, 0.1038319, 0.7739444, 0.1953028),
    },
}
PORT_HOOD_PIE_STILL = {
    531: {
        'Mary, hand, pie and dish': (0.0, 0.0, 0.4140062, 1.0),
        'child, braid and sleeves': (0.3594233, 0.1495674, 0.5293512, 1.0),
        'John, face, cap and collar': (0.5787848, 0.0173053, 0.6431514, 0.2571075),
        'John, uniform, puttees and boots': (0.5314109, 0.1718171, 0.6390319, 1.0),
        'jacket, hand, stick, legs and boots': (0.7095778, 0.1953028, 0.8048404, 1.0),
        'flat cap and face': (0.7440783, 0.0902349, 0.7981462, 0.2212608),
        'raised hand': (0.7940268, 0.2076638, 0.8264676, 0.3485785),
        'wide hat, face and blouse': (0.8589083, 0.092707, 0.945932, 0.3831891),
        'skirt and button boots': (0.8434604, 0.4449938, 1.0, 1.0),
        'pier': (0.6457261, 0.3250927, 0.7085479, 0.4524104),
        'boats': (0.822863, 0.3906057, 1.0, 0.4907293),
    },
}
PORT_HOOD_PIE_MOVEMENT = {
    531: {
        'distant flock and cloud': (0.4186406, 0.0, 0.569516, 0.1458591),
        'wisp': (0.7976313, 0.0012361, 0.9824923, 0.0877627),
        'herring gull': (0.6446962, 0.0, 0.7430484, 0.1804697),
        'left of pier': (0.638517, 0.2731768, 0.7106076, 0.3238566),
        'above boat': (0.8259526, 0.2793572, 0.8568486, 0.3362176),
        'below boat': (0.8069001, 0.4894932, 0.8434604, 0.5290482),
        'open water': (0.9495366, 0.2843016, 1.0, 0.3893696),
    },
}
NEWS_WARD_STILL = {
    532: {
        'Mother, sleeves, hands and boots': (0.0906282, 0.0815822, 0.376931, 1.0),
        'Mary, hat, gloves and case': (0.4593203, 0.0, 0.692585, 1.0),
    },
    533: {
        'Mary, cap and apron': (0.0, 0.0, 0.3120494, 1.0),
        'Both hands, sleeping boy, fist, cuff and pinstripes': (0.2574665, 0.3411619, 0.6683831, 1.0),
        'Three patients, cup, page and hands': (0.7409887, 0.0, 1.0, 0.3349815),
        'Chart, beds and pillows': (0.7929969, 0.3349815, 1.0, 0.7416564),
        'Bedclothes': (0.6683831, 0.6131026, 1.0, 1.0),
    },
}
NEWS_WARD_MOVEMENT = {
    532: {
        'cloud': (0.6946447, 0.0024722, 0.9989701, 0.1174289),
        'near gull': (0.6946447, 0.1038319, 0.8522142, 0.2941904),
        'far gull': (0.8465499, 0.1038319, 0.9989701, 0.2941904),
        'water': (0.6946447, 0.4066749, 0.9989701, 0.5364648),
    },
    533: {
        'lamp': (0.315654, 0.0, 0.4062822, 0.2398022),
        'coals': (0.6755922, 0.1940667, 0.7399588, 0.3436341),
        'reflection': (0.6755922, 0.4437577, 0.7821833, 0.6106304),
    },
}
GAELIC_SCHOOLS_STILL = {
    540: {
        'faces, clothes, hands, paper, stick and boots': (0.3419155509783728, 0.0, 1.0, 1.0),
        'coat': (0.30123583934088566, 0.4907292954264524, 0.3419155509783728, 1.0),
        'hem': (0.20442842430484037, 0.927070457354759, 0.30123583934088566, 1.0),
    },
}
GAELIC_SCHOOLS_MOVEMENT = {
    540: {
        'cloud': (0.14212152420185376, 0.0, 0.3367662203913491, 0.24598269468479605),
        'water': (0.16220391349124613, 0.30902348578491967, 0.3290422245108136, 0.38813349814585907),
        'snow': (0.0, 0.0, 0.3367662203913491, 0.5636588380716935),
        'near powder': (0.004634397528321318, 0.8627935723114957, 0.18949536560247168, 0.9913473423980222),
        'far powder': (0.19309989701338826, 0.5636588380716935, 0.28166838311019565, 0.6946847960444994),
        'lower snow': (0.0, 0.5488257107540173, 0.2893923789907312, 1.0),
    },
}
BOARD_STILL = {
    215: {
        'window, Lachlan and Marion': (0, 0, .354, .545),
        'neighbours and pottery on the right': (.63, 0, 1, .545),
        'Angus, his neighbour and the other singers': (0, .246, 1, .50),
        'all six pairs of hands and the far loop of wool': (0, .50, 1, .60),
        'left end of the board and wet wool': (0, .60, .230, .68),
        'near bonnet and exposed pine between reflections': (.35, .60, .505, .68),
        'right end of the board and wet wool': (.63, .60, 1, .68),
        'near wool, hands, sleeves and foreground singers': (0, .68, 1, 1),
    },
}
BOARD_MOVEMENT = {
    215: {
        'candle in glass': (.471, .052, .505, .12),
        'logs beside the lantern': (.433, .027, .465, .102),
        'pine on the left': (.257, .612, .32, .652),
        'pine on the right': (.53, .612, .602, .668),
    },
}
ANGUS_RECORDINGS = (202, 203, 204, 205, 206, 208, 209, 210, 211, 212, 213, 214, 216, 217, 218, 219, 220, 222, 223, 224, 225, 226, 227, 240, 241, 242, 245, 246, 247, 248, 'sA2')
SPINDLE_RECORDINGS = (2, 5, 6, 55)
CLACHAN_RECORDINGS = (3, 4, 'sK1')
VOYAGE_RECORDINGS = (7, 8, 9, 10, 11)
KIRSTY_RECORDINGS = (*SPINDLE_RECORDINGS, *CLACHAN_RECORDINGS, *VOYAGE_RECORDINGS,
                     30, 35, 33, 34, 40, 53, 50, 58, 51, 52, 54)

# These WebPs store one four-second cycle. Two plays must reproduce the
# original eight seconds of decoded RGBA bytes, including transparent pixels.
FOUR_SECOND_LOOPS = {
    210: '73471ac0c727d72dc7e5ffc3e97bd4120de9cb0e669add26d35c020e470f6a18',
    211: 'd3df6ad1945f83ea41a0f9b7ca6314fb090ec642b8c680ec86e07ec0c9559142',
    510: '8331fde34c5a233e27bf0015baa854609e68ef10ddbb921e88765cb2be6b1e97',
    511: 'b0398bfefba304e32381e749928666fb05703d1826f76e70d2b4aa172f496a8c',
    513: '05231ff5c34513516edf992e5e8eba86c5bd2d0c7351b8294108958e85f68b56',
}


def check_recording(passage):
    # Check that the surroundings move while people and the things they hold stay still.
    def bounds(image, region):
        # For these scenes include the last partial pixel in both protected and
        # moving areas when scaling to the clip.
        if passage in (522, 523, 524, 542, 525, 526, 527, 528, 535, 529, 530, 534, 531, 532, 533, 540):
            return tuple(fn(x * size) for fn, x, size in zip(
                (math.floor, math.floor, math.ceil, math.ceil), region, image.size * 2))
        return tuple(int(x * size) for x, size in zip(region, image.size * 2))

    def crop(image, region):
        return image.crop(bounds(image, region))

    stem = 'title' if passage == 215 else str(passage)
    if passage == 202:
        folder, protected, movement, tolerance = 'family-names', NAMES_STILL, NAMES_MOVEMENT, 0
    elif passage == 203:
        folder, protected, movement, tolerance = 'kinloch-hill', HILL_STILL, HILL_MOVEMENT, 0
    elif passage == 204:
        folder, protected, movement, tolerance = 'unfinished-tale', TALE_STILL, TALE_MOVEMENT, 0
    elif passage == 205:
        folder, protected, movement, tolerance = 'effie-shore', SHORE_STILL, SHORE_MOVEMENT, 0
    elif passage == 206:
        folder, protected, movement, tolerance = 'knotted-string', STRING_STILL, STRING_MOVEMENT, 0
    elif passage == 208:
        folder, protected, movement, tolerance = 'winter-visitor', VISITOR_STILL, VISITOR_MOVEMENT, 0
    elif passage == 209:
        folder, protected, movement, tolerance = 'backland-brook', BROOK_STILL, BROOK_MOVEMENT, 0
    elif passage == 210:
        folder, protected, movement, tolerance = 'spring-axe', AXE_STILL, AXE_MOVEMENT, 0
    elif passage == 211:
        folder, protected, movement, tolerance = 'shore-trade', TRADE_STILL, TRADE_MOVEMENT, 0
    elif passage == 212:
        folder, protected, movement, tolerance = 'brook-question', QUESTION_STILL, QUESTION_MOVEMENT, 0
    elif passage == 213:
        folder, protected, movement, tolerance = 'long-board', LONG_STILL, LONG_MOVEMENT, 0
    elif passage == 214:
        folder, protected, movement, tolerance = 'fair-price', PRICE_STILL, PRICE_MOVEMENT, 0
    elif passage == 'sA2':
        folder, protected, movement, tolerance = 'basket-maker', MAKER_STILL, MAKER_MOVEMENT, 0
    elif passage == 216:
        folder, protected, movement, tolerance = 'close-to-the-floor', DANCE_STILL, DANCE_MOVEMENT, 0
    elif passage == 217:
        folder, protected, movement, tolerance = 'wedding-crossings', WEDDING_STILL, WEDDING_MOVEMENT, 0
    elif passage == 218:
        folder, protected, movement, tolerance = 'first-winter', HOUSE_STILL, HOUSE_MOVEMENT, 0
    elif passage == 219:
        folder, protected, movement, tolerance = 'who-helped', DUSK_STILL, DUSK_MOVEMENT, 0
    elif passage == 220:
        folder, protected, movement, tolerance = 'after-the-rain', FIELD_STILL, FIELD_MOVEMENT, 0
    elif passage == 222:
        folder, protected, movement, tolerance = 'meal-in-the-barrel', MEAL_STILL, MEAL_MOVEMENT, 0
    elif passage == 223:
        folder, protected, movement, tolerance = 'board-against-the-wall', FAREWELL_STILL, FAREWELL_MOVEMENT, 0
    elif passage == 224:
        folder, protected, movement, tolerance = 'unsigned-petition', PETITION_STILL, PETITION_MOVEMENT, 0
    elif passage == 225:
        folder, protected, movement, tolerance = 'that-is-why', REFUSAL_STILL, REFUSAL_MOVEMENT, 0
    elif passage == 226:
        folder, protected, movement, tolerance = 'standing-to-speak', SPEAKING_STILL, SPEAKING_MOVEMENT, 0
    elif passage == 227:
        folder, protected, movement, tolerance = 'road-in-the-dark', NIGHT_STILL, NIGHT_MOVEMENT, 0
    elif passage == 240:
        folder, protected, movement, tolerance = 'whose-are-we', FAMILY_STILL, FAMILY_MOVEMENT, 0
    elif passage == 241:
        folder, protected, movement, tolerance = 'the-petition', LETTER_STILL, LETTER_MOVEMENT, 0
    elif passage == 502:
        folder, protected, movement, tolerance = 'the-district-nurse', DISTRICT_STILL, DISTRICT_MOVEMENT, 0
    elif passage == 503:
        folder, protected, movement, tolerance = 'antigonish', ANTIGONISH_STILL, ANTIGONISH_MOVEMENT, 0
    elif passage == 505:
        folder, protected, movement, tolerance = 'antigonish-station', STATION_STILL, STATION_MOVEMENT, 0
    elif passage == 506:
        folder, protected, movement, tolerance = 'johns-letter', JOHN_STILL, JOHN_MOVEMENT, 0
    elif passage == 507:
        folder, protected, movement, tolerance = 'halifax-market', MARKET_STILL, MARKET_MOVEMENT, 0
    elif passage == 512:
        folder, protected, movement, tolerance = 'johns-question', JOHNS_QUESTION_STILL, JOHNS_QUESTION_MOVEMENT, 0
    elif passage == 513:
        folder, protected, movement, tolerance = 'ten-minutes', TEN_MINUTES_STILL, TEN_MINUTES_MOVEMENT, 0
    elif passage == 514:
        folder, protected, movement, tolerance = 'news-from-france', NEWS_STILL, NEWS_MOVEMENT, 0
    elif passage == 515:
        folder, protected, movement, tolerance = 'every-name', EVERY_NAME_STILL, EVERY_NAME_MOVEMENT, 0
    elif passage in (516, 'sM2'):
        folder, protected, movement, tolerance = 'a-letter-in-gaelic', GAELIC_LETTER_STILL, GAELIC_LETTER_MOVEMENT, 0
    elif passage in (517, 518):
        folder, protected, movement, tolerance = 'the-vote', VOTE_STILL, VOTE_MOVEMENT, 0
    elif passage in (519, 521):
        folder, protected, movement, tolerance = 'boots-and-searchlights', BOOTS_STILL, BOOTS_MOVEMENT, 0
    elif passage in (522, 523):
        folder, protected, movement, tolerance = 'frank-and-mary', FRANK_STILL, FRANK_MOVEMENT, 0
    elif passage in (524, 542):
        folder, protected, movement, tolerance = 'frank-on-home', HOME_STILL, HOME_MOVEMENT, 0
    elif passage == 525:
        folder, protected, movement, tolerance = 'armistice-day', ARMISTICE_STILL, ARMISTICE_MOVEMENT, 0
    elif passage in (526, 527):
        folder, protected, movement, tolerance = 'camiers-and-home', CAMIERS_HOME_STILL, CAMIERS_HOME_MOVEMENT, 0
    elif passage in (528, 535):
        folder, protected, movement, tolerance = 'bluebird-and-the-caravan', ROAD_STILL, ROAD_MOVEMENT, 0
    elif passage == 529:
        folder, protected, movement, tolerance = 'the-boston-states', BOSTON_STATES_STILL, BOSTON_STATES_MOVEMENT, 0
    elif passage in (530, 534):
        folder = 'winter-quilt-and-autumn-rain'
        protected, movement, tolerance = PORT_HOOD_WEATHER_STILL, PORT_HOOD_WEATHER_MOVEMENT, 0
    elif passage == 531:
        folder = 'a-pie-at-port-hood'
        protected, movement, tolerance = PORT_HOOD_PIE_STILL, PORT_HOOD_PIE_MOVEMENT, 0
    elif passage in (532, 533):
        folder = 'news-from-the-telegraph-office'
        protected, movement, tolerance = NEWS_WARD_STILL, NEWS_WARD_MOVEMENT, 0
    elif passage == 540:
        folder = 'gaelic-in-the-schools'
        protected, movement, tolerance = GAELIC_SCHOOLS_STILL, GAELIC_SCHOOLS_MOVEMENT, 0
    elif passage == 'sM1':
        folder, protected, movement, tolerance = 'witley-camp', WITLEY_STILL, WITLEY_MOVEMENT, 0
    elif passage == 511:
        folder, protected, movement, tolerance = 'beside-john', BEDSIDE_STILL, BEDSIDE_MOVEMENT, 0
    elif passage == 510:
        folder, protected, movement, tolerance = 'ward-at-bramshott', BRAMSHOTT_STILL, BRAMSHOTT_MOVEMENT, 0
    elif passage == 509:
        folder, protected, movement, tolerance = 'london-rain', LONDON_STILL, LONDON_MOVEMENT, 0
    elif passage == 508:
        folder, protected, movement, tolerance = 'aboard-missinabie', MISSINABIE_STILL, MISSINABIE_MOVEMENT, 0
    elif passage == 248:
        folder, protected, movement, tolerance = 'the-milling-board', LAST_BOARD_STILL, LAST_BOARD_MOVEMENT, 0
    elif passage == 247:
        folder, protected, movement, tolerance = 'money-in-your-boot', WOODS_STILL, WOODS_MOVEMENT, 0
    elif passage == 246:
        folder, protected, movement, tolerance = 'letters-from-boston', BOSTON_STILL, BOSTON_MOVEMENT, 0
    elif passage == 245:
        folder, protected, movement, tolerance = 'across-the-strait', STRAIT_STILL, STRAIT_MOVEMENT, 0
    elif passage == 242:
        folder, protected, movement, tolerance = 'back-land', BACK_LAND_STILL, BACK_LAND_MOVEMENT, 0
    elif passage == 215:
        folder, protected, movement, tolerance = 'milling-board', BOARD_STILL, BOARD_MOVEMENT, 0
    elif passage in CLACHAN_RECORDINGS:
        folder, protected, movement, tolerance = 'clachan', CLACHAN_STILL, CLACHAN_MOVEMENT, 0
    elif passage in VOYAGE_RECORDINGS:
        folder, protected, movement, tolerance = 'hector', VOYAGE_STILL, VOYAGE_MOVEMENT, 0
    elif passage in SPINDLE_RECORDINGS:
        folder, protected, movement, tolerance = 'spindle', SPINDLE_STILL, SPINDLE_FIRE, 0
    else:
        # Resampling can shift a few levels at the edge of a snowy patch.
        folder, protected, movement, tolerance = 'hector', STILL, ENVIRONMENT, 7
    with Image.open(ROOT / f'docs/review-pictures/{folder}/{stem}-motion.webp') as clip:
        expected_size = (270, 112) if passage == 540 else (1056, 440)
        expected_frames = 80 if passage in FOUR_SECOND_LOOPS else 160
        assert clip.size == expected_size and clip.n_frames == expected_frames and clip.info['loop'] == 0
        if passage in FOUR_SECOND_LOOPS:
            playback = hashlib.sha256()
        first = clip.convert('RGB')
        if passage in (*ANGUS_RECORDINGS, 215, 502, 503, 505, 506, 507, 508, 509, 510, 511, 'sM1', 512, 513, 514, 515, 516, 'sM2', 517, 518, 519, 521, 522, 523, 524, 542, 525, 526, 527, 528, 535, 529, 530, 534, 531, 532, 533, 540):
            # The recording must retain the same framing as the standalone painting.
            with Image.open(ROOT / f'docs/review-pictures/{folder}/{stem}.webp') as painting:
                still = painting.convert('RGB').resize(first.size)
            if passage == 540:
                # Use the phone framing check from 213 for the direct game capture.
                # Fractional screen coordinates affect fine edges on the phone.
                size = (194, 81)
                difference = ImageChops.difference(first.resize(size), still.resize(size)).convert('L')
                assert ImageStat.Stat(difference).rms[0] < 12
                recorded = hashlib.sha256()
            else:
                difference = ImageChops.difference(first, still).convert('L')
                assert sum(difference.histogram()[40:]) < .01 * first.width * first.height
        phone = first.resize((340, 142))
        if passage == 219:
            # The first frame must include the owl against the brighter sky.
            assert sum(phone.convert('L').crop((287, 21, 314, 33)).histogram()[:105]) > 25
        if passage == 514:
            # The sky in the source painting is empty. Keep the bird in both exports.
            for scene in (phone, still.resize(phone.size)):
                sky = scene.convert('L').crop((280, 2, 312, 23))
                assert sum(sky.histogram()[:110]) > 25
        opening = Image.new('L', phone.size)
        for frame in range(160):
            index = frame % clip.n_frames
            clip.seek(index)
            image = clip.convert('RGB')
            assert clip.info['duration'] == 50
            if passage in FOUR_SECOND_LOOPS:
                assert clip.info['timestamp'] == 50 * index
                playback.update(clip.convert('RGBA').tobytes())
            if passage == 540:
                assert clip.info['timestamp'] == 50 * frame
                recorded.update(hashlib.sha256(image.tobytes()).hexdigest().encode())
            delta = ImageChops.difference(image, first)
            for name, region in protected[passage].items():
                assert max(high for _, high in crop(delta, region).getextrema()) <= tolerance, (passage, frame, name)
            if passage == 508:
                # Follow the slope of the top rail where the wave rectangle includes the ship.
                for x in range(int(.77 * image.width), image.width):
                    top = int((315 + .225 * (x * 1942 / image.width - 1500)) * image.height / 809)
                    assert not delta.crop((x, top, x + 1, image.height)).getbbox(), (passage, frame, x)
            if passage in (224, 225, 226, 227, 240, 241, 242, 245, 246, 247, 248, 502, 503, 505, 506, 507, 508, 509, 510, 511, 'sM1', 512, 513, 514, 515, 516, 'sM2', 517, 518, 519, 521, 522, 523, 524, 542, 525, 526, 527, 528, 535, 529, 530, 534, 531, 532, 533, 540):
                # No pixel may change outside the named areas of the setting.
                for region in movement[passage].values():
                    delta.paste(0, bounds(delta, region))
                assert delta.getbbox() is None, (passage, frame, delta.getbbox())
            if frame < 40:
                change = ImageChops.difference(image.resize(phone.size), phone)
                opening = ImageChops.lighter(opening, change.convert('L'))
        if passage in FOUR_SECOND_LOOPS:
            assert playback.hexdigest() == FOUR_SECOND_LOOPS[passage], passage
        if passage == 540:
            # All 160 RGB frames in order, independently checked against gameplay.
            assert recorded.hexdigest() == 'adc58c8db5c2db30803ba911ba3c160a15971cc67aa4d0f61f31775701895ad9'
        for name, region in movement[passage].items():
            # A star may occupy only one bright pixel in the phone view.
            minimum = 1 if passage == 227 and name.startswith('star ') else 5
            assert sum(crop(opening, region).histogram()[8:]) >= minimum, (passage, name)


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    page.goto(SITE + 'milling-table/#character=angus', timeout=90000)
    pictures = {}
    letter_descriptions = {}
    vote_descriptions = {}
    france_descriptions = {}
    returns = {}
    road_descriptions = {}
    district_descriptions = {}
    news_descriptions = {}
    petition_descriptions = {}
    for passage in (23, *KIRSTY_RECORDINGS, *ANGUS_RECORDINGS, 'sA1', 207, 215, 221, 502, 503, 504, 505, 506, 507, 508, 509, 510, 511, 'sM1', 512, 513, 514, 515, 516, 'sM2', 517, 518, 519, 521, 522, 523, 524, 542, 525, 526, 527, 528, 535, 529, 530, 534, 531, 532, 533, 540, 543, 541, 520):
        if passage in ('sK1', 'sA1', 'sA2', 'sM1', 'sM2'):
            page.evaluate('key => renderSecret(key)', passage)
        else:
            page.evaluate('id => render(String(id))', passage)
        urls = page.locator('#sheet svg.art image').evaluate_all(
            'images => images.map(image => image.href.baseVal)')
        if passage == 213:
            # The still includes the chickadee, which the game draws over the painting.
            art = page.locator('#sheet svg.art').first
            assert art.locator('[data-animal=chickadee]').count() == 1
            art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
            board = frame(art)
        elif passage == 219:
            # The owl is a separate discovery in the book. Compare its resting position too.
            art = page.locator('#sheet svg.art').first
            assert art.locator('[data-animal=owl]').count() == 1
            art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
            dusk = frame(art)
            owl = art.locator('[data-animal=owl]')
            owl.evaluate("e => e.style.visibility = 'hidden'")
            empty_sky = frame(art)
            owl.evaluate("e => e.style.removeProperty('visibility')")
        elif passage == 223:
            # The hare is painted in the grass. Keep its discovery target in the book.
            assert page.locator('#sheet svg.art [data-animal=hare]').count() == 1
        elif passage in (240, 502):
            # As at 205, the book draws the discoverable gull over the painting.
            art = page.locator('#sheet svg.art').first
            gull = art.locator('[data-animal=gull]')
            assert gull.count() == 1 and gull.get_attribute('role') == 'button'
            assert gull.get_attribute('tabindex') == '0'
            art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
            resting = frame(art)
            gull.evaluate("e => e.style.visibility = 'hidden'")
            change = ImageChops.difference(resting, frame(art)).convert('L')
            gull.evaluate("e => e.style.removeProperty('visibility')")
            if passage == 502:
                notes = art.locator('[data-tip]').evaluate_all(
                    'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
                assert set(notes) == {'Officer', 'Veil', 'Blouse and skirt', 'Button boots', 'Wide hat'}
            sky = (DISTRICT_MOVEMENT if passage == 502 else FAMILY_MOVEMENT)[passage]['gull in open sky']
            box = tuple(int(x * size) for x, size in zip(sky, change.size * 2))
            assert sum(change.crop(box).histogram()[8:]) > 20
        elif passage == 503:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {'Officer', 'Veil', 'Wool cloth', 'Work boots', 'Flat cap', 'Matron'}
            assert art.locator('[data-animal]').count() == 0
        elif passage == 504:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {'Blackboard', 'Schoolchildren', 'Blouse and skirt', 'Button boots', 'Slate'}
            assert page.evaluate('STORY[504].snd') == []
        elif passage == 505:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {
                'Train', 'Blouse and skirt', 'Button boots', 'Wide hat', 'Wool cloth', 'Work boots',
                'Flat cap', 'Felt hat', 'Officer', 'Veil', 'Matron', 'Uniform', 'Puttees and boots', 'Service cap',
                'The band', 'Sandwiches', 'Station bench', 'A wave', 'Mary’s bag',
            }
            assert page.evaluate('STORY[505].snd') == [['train', .6], ['crowd', .5], ['snare', .3]]
        elif passage == 506:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {'Letter', 'Envelope', 'Service dress hat'}
            assert page.evaluate('STORY[506].snd') == [['roomtone', .3]]
        elif passage == 507:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {
                'Officer', 'Veil', 'Blouse and skirt', 'Button boots', 'Wide hat', 'Wool cloth',
                'Work boots', 'Felt hat', 'Flat cap', 'Ash-splint baskets', 'A basket with a lid',
                'The price', 'Making change', 'Eggs', 'Fish', 'Wrapping paper',
            }
            assert page.evaluate('STORY[507].snd') == [['crowd', .6]]
        elif passage == 'sM1':
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert notes == ['Army hut', 'Officer', 'Veil', 'Uniform', 'Puttees and boots', 'Service cap']
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            camp_description = art.get_attribute('aria-label')
        elif passage in (512, 513):
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {'Wounded soldier', 'Officer', 'Veil'}
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert page.evaluate('id => STORY[id].snd', passage) == [['roomtone', .4]]
            if passage == 512:
                question_description = art.get_attribute('aria-label')
            else:
                ten_minutes_description = art.get_attribute('aria-label')
        elif passage == 514:
            art = page.locator('#sheet svg.art').first
            news_description = art.get_attribute('aria-label')
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert notes == ['Officer', 'Veil', 'Uniform', 'Puttees and boots', 'Service cap']
            assert page.evaluate('STORY[514].snd') == [['wind', .4], ['rain', .2]]
            assert not art.locator('[data-glint], .anim-breathe, .story-lid').count()
            bird = art.locator('[data-animal=blackbird]')
            assert bird.count() == 1 and bird.get_attribute('role') == 'button'
            assert bird.get_attribute('tabindex') == '0'
            art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
            news = frame(art)
            bird.evaluate("e => e.style.visibility = 'hidden'")
            news_sky = frame(art)
            bird.evaluate("e => e.style.removeProperty('visibility')")
        elif passage == 515:
            art = page.locator('#sheet svg.art').first
            list_description = art.get_attribute('aria-label')
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert notes == ['Casualty list', 'Nurse’s veil']
            assert page.evaluate('!STORY[515].snd.length && quietPassage("515")')
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert art.locator('.letter-dust').count() == 10
        elif passage in (516, 'sM2'):
            art = page.locator('#sheet svg.art').first
            letter_descriptions[passage] = art.get_attribute('aria-label')
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            expected = {'Letter', 'Blacked-out words'} if passage == 516 else {'Songbook', 'Nurse’s veil'}
            assert set(notes) == expected
            assert not art.locator('[data-animal], .anim-breathe, .story-lid').count()
            assert art.locator('[data-glint=g5]').count() == int(passage == 516)
        elif passage in (517, 518):
            art = page.locator('#sheet svg.art').first
            vote_descriptions[passage] = art.get_attribute('aria-label')
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => nodes.map(node => node.dataset.tip.split("|")[0])')
            expected = ['Wounded soldier', 'Officer', 'Veil'] * 2 if passage == 517 else ['Letter', 'Newspaper']
            assert sorted(notes) == sorted(expected)
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert art.locator('.letter-dust').count() == 10
            assert art.locator('.bramshott-light').count() == 1
            if passage == 518:
                assert page.evaluate('!STORY[518].snd.length && quietPassage("518")')
        elif passage in (519, 521):
            art = page.locator('#sheet svg.art').first
            france_descriptions[passage] = art.get_attribute('aria-label')
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => nodes.map(node => node.dataset.tip.split("|")[0])')
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            if passage == 519:
                assert set(notes) == {'Stationary hospital', 'The Red Ensign', 'Officer', 'Veil',
                                      'Uniform', 'Puttees and boots', 'Service cap'}
                assert art.locator('.field-snow, .field-flurry').count() == 80
                assert art.locator('.bubble-rings').count() == 3
            else:
                assert set(notes) == {'Searchlights', 'Stationary hospital'}
                beams = art.locator('.camp-west, .camp-east')
                assert beams.count() == 2
                art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
                camp = frame(art)
                beams.evaluate_all("nodes => nodes.forEach(e => e.style.visibility = 'hidden')")
                unlit = frame(art)
                beams.evaluate_all("nodes => nodes.forEach(e => e.style.removeProperty('visibility'))")
        elif passage in (522, 523, 524, 542):
            art = page.locator('#sheet svg.art').first
            france_descriptions[passage] = art.get_attribute('aria-label')
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => nodes.map(node => node.dataset.tip.split("|")[0])')
            papers = {522: 4, 523: 3, 524: 2, 542: 1}
            assert sorted(notes) == ['Officer', 'Veil'] + ['Wounded soldier'] * papers[passage]
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert art.locator('.bramshott-light ellipse').count() == 2
            assert art.locator('.letter-dust').count() == (5 if passage in (524, 542) else 8)
        elif passage == 525:
            art = page.locator('#sheet svg.art').first
            france_descriptions[passage] = art.get_attribute('aria-label')
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip))]')
            assert notes == page.evaluate(
                '[MTX.flags525, MTX.blouse, MTX.wboots, MTX.wide, MTX.jacket, MTX.mboots,'
                ' MTX.flatcap, MTX.felt, MTX.officer, MTX.veil, MTX.tunic, MTX.puttees, MTX.peaked]')
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert art.locator('.armistice-cloud').count() == 1
            assert art.locator('.armistice-flight').count() == 3
            assert art.locator('.armistice-wing').count() == 6
        elif passage in (526, 527, 531):
            art = page.locator('#sheet svg.art').first
            assert art.get_attribute('data-clachan') == str(passage)
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip))]')
            expected = ('[MTX.stationary, MTX.officer, MTX.veil]' if passage == 526 else
                        '[MTX.veil, MTX.blouse, MTX.wboots, MTX.wide, MTX.tunic, MTX.puttees, MTX.peaked]')
            if passage == 531:
                expected = ('[MTX.veil, MTX.jacket, MTX.mboots, MTX.flatcap, MTX.blouse, MTX.wboots, '
                            'MTX.wide, MTX.tunic, MTX.puttees, MTX.peaked]')
                assert notes == page.evaluate(expected)
                assert art.locator('[data-tip]').count() == 10
                assert art.locator('.port-crest').count() == 6 and art.locator('.port-glint').count() == 3
            else:
                assert set(notes) == set(page.evaluate(expected))
            assert not art.locator('[data-glint], .anim-breathe, .story-lid').count()
            assert art.locator('.coast-flight').count() == 5
            assert art.locator('.coast-cloud').count() == (2 if passage == 531 else 1)
            gull = art.locator('[data-animal=gull]')
            assert gull.count() == 1 and gull.get_attribute('role') == 'button'
            assert gull.get_attribute('tabindex') == '0'
            assert gull.locator('.coast-bank image').count() == 1
            assert gull.locator('.coast-bank image').get_attribute('href').startswith('data:image/webp;base64,')
            art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
            resting = frame(art)
            gull.evaluate("e => e.style.visibility = 'hidden'")
            returns[passage] = (art.get_attribute('aria-label'), resting, frame(art))
            gull.evaluate("e => e.style.removeProperty('visibility')")
        elif passage in (528, 535):
            art = page.locator('#sheet svg.art').first
            assert art.get_attribute('data-clachan') == str(passage)
            road_descriptions[passage] = art.get_attribute('aria-label')
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip))]')
            expected = '[MTX.gaelchurch, MTX.car, MTX.veil]' if passage == 528 else '[MTX.gaelchurch, MTX.veil]'
            assert notes == page.evaluate(expected)
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert art.locator('.road-flight').count() == 3
            assert art.locator('.armistice-wing').count() == 6
            assert art.locator('.coast-cloud').count() == 1
            assert art.locator('.port-crest').count() == 2
            assert art.locator('.port-glint').count() == 3
        elif passage == 529:
            art = page.locator('#sheet svg.art').first
            assert art.get_attribute('data-clachan') == '529'
            boston_description = art.get_attribute('aria-label')
            veil = art.locator('[data-tip]')
            assert veil.count() == 1 and veil.get_attribute('data-tip') == page.evaluate('MTX.veil')
            assert veil.get_attribute('aria-label') == 'Veil'
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert art.locator('.road-flight').count() == 3
            assert art.locator('.armistice-wing').count() == 6
            assert art.locator('.coast-cloud').count() == 3
        elif passage in (530, 534):
            art = page.locator('#sheet svg.art').first
            assert art.get_attribute('data-clachan') == str(passage)
            district_descriptions[passage] = art.get_attribute('aria-label')
            tips = art.locator('[data-tip]')
            assert tips.evaluate_all('els => els.map(e => e.dataset.tip)') == page.evaluate(
                '[MTX.gaelchurch, MTX.flunurse, MTX.veil]')
            assert tips.evaluate_all("els => els.map(e => e.getAttribute('aria-label'))") == [
                'Church', 'Nursing in the flu', 'Veil']
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert art.locator('.port-crest').count() == (6 if passage == 530 else 7)
            if passage == 530:
                assert art.locator('.district-rain').count() == 12 and art.locator('.london-ring').count() == 7
            else:
                assert art.locator('.quilt-snow').count() == 6 and art.locator('.coast-cloud').count() == 1
        elif passage in (532, 533):
            art = page.locator('#sheet svg.art').first
            assert art.get_attribute('data-clachan') == str(passage)
            news_descriptions[passage] = art.get_attribute('aria-label')
            tips = art.locator('[data-tip]')
            expected = ('[MTX.officer, MTX.veil, MTX.blouse, MTX.wboots, MTX.wide]' if passage == 532
                        else '[MTX.patient, MTX.officer, MTX.veil]')
            notes = page.evaluate(expected)
            assert tips.evaluate_all('els => els.map(e => e.dataset.tip)') == notes
            assert tips.evaluate_all("els => els.map(e => e.getAttribute('aria-label'))") == [
                text.split('|')[0] for text in notes]
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            if passage == 532:
                assert art.locator('.port-crest').count() == 14 and art.locator('.strait-wisp').count() == 1
                gulls = art.locator('.strait-gull')
                assert gulls.count() == art.locator('.strait-wing').count() == 2
                art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
                lane = frame(art)
                gulls.evaluate_all("els => els.forEach(e => e.style.visibility = 'hidden')")
                empty = frame(art)
                gulls.evaluate_all("els => els.forEach(e => e.style.removeProperty('visibility'))")
            else:
                assert art.locator('.ward-lamp').count() == 1 and art.locator('.ward-coals').count() == 2
        elif passage in (540, 543, 541):
            art = page.locator('#sheet svg.art').first
            assert art.get_attribute('data-clachan') == str(passage)
            petition_descriptions[passage] = art.get_attribute('aria-label')
            tips = art.locator('[data-tip]')
            expected = {540: '[MTX.gaelchurch, MTX.veil, MTX.jacket, MTX.mboots, MTX.flatcap]',
                        543: '[MTX.veil, MTX.blouse, MTX.wboots, MTX.wide]',
                        541: '[MTX.blackboard, MTX.failte, MTX.homenurse, MTX.veil]'}
            notes = page.evaluate(expected[passage])
            assert tips.evaluate_all('els => els.map(e => e.dataset.tip)') == notes
            assert tips.evaluate_all("els => els.map(e => e.getAttribute('aria-label'))") == [
                text.split('|')[0] for text in notes]
            veil = tips.and_(page.locator('[aria-label="Veil"]'))
            assert 'wartime veil' in veil.get_attribute('aria-description')
            if passage == 540:
                assert art.locator('.petition-cloud, .petition-powder, .petition-near, .petition-far').count() == 8
            else:
                assert not art.locator('.atlantic-motion').count()
            assert not art.locator('[data-animal], [data-glint], .anim-breathe, .story-lid').count()
            assert not art.evaluate("e => e.getAnimations({subtree:true}).some(a => a.playState === 'running')")
        elif passage == 511:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {'Wounded soldier', 'Officer', 'Veil'}
            assert art.locator('[data-animal]').count() == 0
            glint = art.locator('[data-glint=g4]')
            assert glint.is_visible() and glint.get_attribute('role') == 'button'
            assert glint.get_attribute('tabindex') == '0'
            assert page.evaluate('STORY[511].snd') == [['roomtone', .4]]
        elif passage == 510:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {'Wounded soldier', 'Officer', 'Veil'}
            assert art.locator('[data-animal]').count() == 0
            assert page.evaluate('STORY[510].snd') == [['roomtone', .5], ['rain', .3]]
        elif passage == 509:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {'Officer', 'Veil'}
            bird = art.locator('[data-chick="1"][data-kind=blackbird][data-animal=blackbird]')
            assert bird.count() == 1 and bird.get_attribute('role') == 'button'
            assert bird.get_attribute('tabindex') == '0'
            assert bird.get_attribute('aria-label') == 'An animal is hiding here'
            assert page.evaluate('STORY[509].snd') == [['rain', .6], ['crowd', .2]]
        elif passage == 508:
            art = page.locator('#sheet svg.art').first
            notes = art.locator('[data-tip]').evaluate_all(
                'nodes => [...new Set(nodes.map(node => node.dataset.tip.split("|")[0]))]')
            assert set(notes) == {
                'The older nurse', 'Mary', 'SS Missinabie', 'Matron', 'Uniform', 'Puttees and boots', 'Service cap',
            }
            assert page.evaluate('STORY[508].snd') == [['swell', .6], ['wind', .5], ['horn', .5]]
        elif passage == 245:
            # The standalone painting lacks the eagle overlay drawn in the book.
            art = page.locator('#sheet svg.art').first
            eagle = art.locator('[data-animal=eagle]')
            assert eagle.count() == 1 and eagle.get_attribute('role') == 'button'
            assert eagle.get_attribute('tabindex') == '0'
            art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
            resting = frame(art)
            eagle.evaluate("e => e.style.visibility = 'hidden'")
            change = ImageChops.difference(resting, frame(art)).convert('L')
            eagle.evaluate("e => e.style.removeProperty('visibility')")
            sky = STRAIT_MOVEMENT[245]['eagle in open sky']
            box = tuple(int(x * size) for x, size in zip(sky, change.size * 2))
            assert sum(change.crop(box).histogram()[8:]) > 20
        elif passage == 247:
            # The book adds the chickadee to the bare stump in the standalone painting.
            art = page.locator('#sheet svg.art').first
            bird = art.locator('[data-animal=chickadee]')
            assert bird.count() == 1 and bird.get_attribute('role') == 'button'
            assert bird.get_attribute('tabindex') == '0'
            art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
            resting = frame(art)
            bird.evaluate("e => e.style.visibility = 'hidden'")
            change = ImageChops.difference(resting, frame(art)).convert('L')
            bird.evaluate("e => e.style.removeProperty('visibility')")
            stump = WOODS_MOVEMENT[247]['chickadee on the stump']
            box = tuple(int(x * size) for x, size in zip(stump, change.size * 2))
            assert sum(change.crop(box).histogram()[8:]) > 20
        elif passage == 242:
            # The fox is in the painting. Keep a single keyboard target in the book.
            fox = page.locator('#sheet svg.art [data-animal=fox]')
            assert fox.count() == 1 and fox.get_attribute('role') == 'button'
            assert fox.get_attribute('tabindex') == '0'
        # Other entries use the main painting itself.
        pictures[passage] = {base64.b64decode(url.split(',', 1)[1]) for url in urls
                             if url.startswith('data:image/webp;base64,')}

    def decode_pictures():
        page.evaluate('Promise.all(Array.from(document.images, image => image.decode()))')

    def assert_no_ending_media(folder, passage):
        # The local server's port or a version query may contain the passage number.
        loaded = page.evaluate('''([folder, number]) => performance.getEntriesByType('resource')
            .map(entry => new URL(entry.name).pathname)
            .filter(path => path.includes('/' + folder + '/') &&
                    path.split('/').pop().split(/[^0-9]+/).includes(number))''', [folder, str(passage)])
        assert not loaded, (passage, loaded)

    def expand_spoiler(passage, section):
        if passage in (55, 542, 528, 535, 529, 531, 541, 'sK1', 'sA1', 'sA2', 'sM1', 'sM2'):
            details = page.locator('#plates details')
            summary = details.locator('summary')
            assert summary.inner_text() == (f'Compare an ending · Passage {passage} (spoiler)' if passage in (55, 542, 528, 535, 529, 531, 541)
                                            else 'Compare a secret location (spoiler)')
            assert not details.evaluate('d => d.open') and not section.count()
            if passage in (528, 535, 529, 531, 541):
                assert page.locator('#heading').inner_text() == f'Mary · Ending {passage}'
                assert page.locator('#plates').inner_text() == summary.inner_text()
                assert not page.locator('#plates img, #plates a, #plates .motion-switch').count()
                body = page.locator('body').inner_text()
                assert all(text not in body for text in ('Bluebird', 'The Health Caravan', 'The Boston States', 'A pie at Port Hood', 'The Petition of 1920', 'fàilte'))
                folder = {529: 'the-boston-states', 531: 'a-pie-at-port-hood', 541: 'gaelic-in-the-schools'}.get(passage, 'bluebird-and-the-caravan')
                assert_no_ending_media(folder, passage)
            if passage == 542:
                assert page.locator('#heading').inner_text() == 'Mary · A hidden ending'
                assert page.locator('#plates').inner_text() == summary.inner_text()
                assert 'Who Helped' not in page.locator('body').inner_text()
                assert not page.locator('#plates img, #plates a, #plates .motion-switch').count()
                assert_no_ending_media('frank-on-home', passage)
            if passage in ('sA2', 'sM1', 'sM2'):
                heading, folder = {
                    'sA2': ('Angus · A second secret location', 'basket-maker'),
                    'sM1': ('Mary · A secret location', 'witley-camp'),
                    'sM2': ('Mary · A second secret location', 'a-letter-in-gaelic'),
                }[passage]
                assert page.locator('#heading').inner_text() == heading
                assert page.locator('#plates').inner_text() == summary.inner_text()
                assert not page.locator('#plates img, #plates .motion-switch').count()
                assert not page.evaluate('''name => performance.getEntriesByType('resource')
                    .some(entry => entry.name.includes('/review-pictures/' + name + '/')
                          && (name !== 'a-letter-in-gaelic' || entry.name.includes('sM2')))''', folder)
            if phone:
                summary.tap()
            else:
                summary.press('Enter')
            section.wait_for()

    page.goto(SITE + 'docs/character-art.html#croft')
    decode_pictures()
    for key, passage, folder, interview in [
        ('angus-family', 240, 'whose-are-we', None),
        ('angus-letter', 241, 'the-petition', None),
        ('angus-backland', 242, 'back-land', None),
        ('angus-strait', 245, 'across-the-strait', None),
        ('angus-boston', 246, 'letters-from-boston', None),
        ('angus-woods', 247, 'money-in-your-boot', None),
        ('angus-last-board', 248, 'the-milling-board', None),
        ('angus-silent', 227, 'road-in-the-dark', None),
        ('angus-speaks', 226, 'standing-to-speak', None),
        ('angus-refusal', 225, 'that-is-why', None),
        ('angus-petition', 224, 'unsigned-petition', None),
        ('angus-farewell', 223, 'board-against-the-wall', None),
        ('angus-meal', 222, 'meal-in-the-barrel', None),
        ('angus-harvest', 220, 'after-the-rain', None),
        ('angus-helped', 219, 'who-helped', None),
        ('angus-winter-house', 218, 'first-winter', None),
        ('angus-wedding', 217, 'wedding-crossings', None),
        ('angus-dance', 216, 'close-to-the-floor', None),
        ('angus-board', 213, 'long-board', None),
        ('angus-maker', 'sA2', 'basket-maker', None),
        ('angus-price', 214, 'fair-price', None),
        ('angus-question', 212, 'brook-question', None),
        ('angus-trade', 211, 'shore-trade', None),
        ('angus-axe', 210, 'spring-axe', None),
        ('angus-brook', 209, 'backland-brook', None),
        ('angus-visitor', 208, 'winter-visitor', None),
        ('angus-township', 'sA1', 'empty-township', None),
        ('angus-string', 206, 'knotted-string', None),
        ('angus-shore', 205, 'effie-shore', None),
        ('angus-tale', 204, 'unfinished-tale', None),
        ('angus-names', 202, 'family-names', None),
        ('angus-hill', 203, 'kinloch-hill', None),
        ('croft', 207, 'angus', 201),
        ('milling-board', 215, 'milling-board', None),
        ('winter', 23, 'hector', 24),
        *(('kirsty-spindle', n, 'spindle', None) for n in SPINDLE_RECORDINGS),
        *(('kirsty-clachan', n, 'clachan', None) for n in CLACHAN_RECORDINGS),
        ('kirsty-hector', 7, 'hector', None),
        ('kirsty-hold', 8, 'hector', None),
        ('kirsty-dance', 9, 'hector', None),
        ('kirsty-oatcakes', 10, 'hector', None),
        ('kirsty-lesson', 11, 'hector', None),
        ('kirsty-door', 23, 'hector', None),
        ('kirsty-road', 30, 'hector', None),
        ('kirsty-turn', 35, 'hector', None),
        ('kirsty-snowshoes', 33, 'hector', None),
        ('kirsty-potatoes', 34, 'hector', None),
        ('kirsty-words', 40, 'hector', None),
        ('kirsty-children', 53, 'hector', None),
        ('kirsty-doorstep', 50, 'hector', None),
        ('kirsty-welcome', 58, 'hector', None),
        ('kirsty-riverfarm', 51, 'hector', None),
        ('kirsty-gaelic', 52, 'hector', None),
        ('kirsty-winter-words', 54, 'hector', None),
        ('schoolhouse', 221, 'road-train', 224),
        ('mary-district', 502, 'the-district-nurse', None),
        ('mary-antigonish', 503, 'antigonish', None),
        ('mary-school', 504, 'school-at-port-hood', None),
        ('mary-station', 505, 'antigonish-station', None),
        ('mary-letter', 506, 'johns-letter', None),
        ('mary-market', 507, 'halifax-market', None),
        ('mary-ship', 508, 'aboard-missinabie', None),
        ('mary-london', 509, 'london-rain', None),
        ('mary-bramshott', 510, 'ward-at-bramshott', None),
        ('mary-beside-john', 511, 'beside-john', None),
        ('mary-witley', 'sM1', 'witley-camp', None),
        ('mary-johns-question', 512, 'johns-question', None),
        ('mary-ten-minutes', 513, 'ten-minutes', None),
        ('mary-news-from-france', 514, 'news-from-france', None),
        ('mary-every-name', 515, 'every-name', None),
        ('mary-gaelic-letter', 516, 'a-letter-in-gaelic', None),
        ('mary-songbook', 'sM2', 'a-letter-in-gaelic', None),
        ('mary-vote', 517, 'the-vote', None),
        ('mary-halifax-news', 518, 'the-vote', None),
        ('mary-boots', 519, 'boots-and-searchlights', None),
        ('mary-searchlights', 521, 'boots-and-searchlights', None),
        ('mary-frank', 522, 'frank-and-mary', None),
        ('mary-thanks', 523, 'frank-and-mary', None),
        ('mary-homeward', 524, 'frank-on-home', None),
        ('mary-helped', 542, 'frank-on-home', None),
        ('mary-armistice', 525, 'armistice-day', None),
        ('mary-camiers', 526, 'camiers-and-home', None),
        ('mary-port-hood-return', 527, 'camiers-and-home', None),
        ('mary-coastal-road', 528, 'bluebird-and-the-caravan', None),
        ('mary-clinics', 535, 'bluebird-and-the-caravan', None),
        ('mary-boston-states', 529, 'the-boston-states', None),
        ('mary-autumn-rain', 530, 'winter-quilt-and-autumn-rain', None),
        ('mary-winter-quilt', 534, 'winter-quilt-and-autumn-rain', None),
        ('mary-port-hood-pie', 531, 'a-pie-at-port-hood', None),
        ('mary-telegraph-news', 532, 'news-from-the-telegraph-office', None),
        ('mary-halifax-ward', 533, 'news-from-the-telegraph-office', None),
        ('mary-winter-petition', 540, 'gaelic-in-the-schools', None),
        ('mary-antigonish-meeting', 543, 'gaelic-in-the-schools', None),
        ('mary-school-word', 541, 'gaelic-in-the-schools', None),
        ('ward', 520, 'road-train', 522),
    ]:
        page.locator('#who').select_option(key)
        page.wait_for_function('key => location.hash === "#" + key', arg=key)
        context = {
            'sA1': 'Secret location · Passage 205',
            'sA2': 'Secret location · Passage 214',
            'sK1': 'Secret location · Passage 4',
            'sM1': 'Secret location · Passage 511',
            'sM2': 'Secret location · Passage 516',
        }.get(passage, f'Passage {passage}')
        label = page.locator('.sub p', has_text=re.compile(context + '$'))
        section = page.locator('#plates section').filter(has=label)
        expand_spoiler(passage, section)
        section.wait_for()
        directory = f'docs/review-pictures/{folder}/'
        stem = 'title' if passage == 215 else str(passage)
        base = directory + stem
        picture = ROOT / (base + '.webp')
        if passage == 213:
            # Allow browser resampling. Compare the bird separately so that an
            # empty stump cannot pass on the strength of the rest of the picture.
            with Image.open(picture) as still:
                assert still.size == (1942, 809)
                size = (194, 81)
                delta = ImageChops.difference(board.resize(size), still.convert('RGB').resize(size)).convert('L')
                assert ImageStat.Stat(delta).rms[0] < 12
                assert ImageStat.Stat(delta.crop((178, 35, 190, 42))).rms[0] < 15
        elif passage == 219:
            with Image.open(picture) as still:
                assert still.size == (1942, 809)
                size = (340, 142)
                book = dusk.resize(size)
                gallery = still.convert('RGB').resize(size)
                sky = empty_sky.resize(size)
                delta = ImageChops.difference(book, gallery).convert('L')
                assert ImageStat.Stat(delta).rms[0] < 12
                # A clickable discovery may still be invisible if the sky clips it.
                for scene in (book, gallery):
                    owl = ImageChops.difference(scene, sky).convert('L').crop((287, 21, 314, 33))
                    assert sum(owl.histogram()[24:]) > 25
        elif passage == 514:
            # Compare the rendered bird as well as the rest of the painting.
            # At 320 the book is narrower than 340. Compare framing at the
            # same scale as 213 to avoid magnifying its border and fine print.
            size = (194, 81)
            with Image.open(picture) as still:
                gallery = still.convert('RGB')
            delta = ImageChops.difference(news.resize(size), gallery.resize(size)).convert('L')
            assert ImageStat.Stat(delta).rms[0] < 12
            box = (280, 2, 312, 23)
            sky = news_sky.resize((340, 142)).convert('L').crop(box)
            assert sum(sky.histogram()[:110]) == 0
            for scene in (news, gallery):
                bird = scene.resize((340, 142)).convert('L').crop(box)
                assert sum(ImageChops.subtract(sky, bird).histogram()[75:]) > 25
        elif passage == 521:
            # The book draws both shafts separately. The gallery still must contain them.
            size = (194, 81)
            with Image.open(picture) as still:
                gallery = still.convert('RGB').resize(size)
            delta = ImageChops.difference(camp.resize(size), gallery).convert('L')
            assert ImageStat.Stat(delta).rms[0] < 12
            for scene in (camp.resize(size), gallery):
                light = ImageChops.subtract(scene, unlit.resize(size)).convert('L')
                for box in ((101, 3, 114, 13), (116, 3, 129, 13)):
                    assert sum(light.crop(box).histogram()[12:]) >= 20
        elif passage in (526, 527, 531):
            # The resting gull is a separate layer in the game and part of the gallery still.
            _, book, sky = returns[passage]
            with Image.open(picture) as still:
                gallery = still.convert('RGB')
            size = (194, 81)
            delta = ImageChops.difference(book.resize(size), gallery.resize(size)).convert('L')
            assert ImageStat.Stat(delta).rms[0] < 12
            size = (340, 142)
            region = (PORT_HOOD_PIE_MOVEMENT[531]['herring gull'] if passage == 531
                      else CAMIERS_HOME_MOVEMENT[passage]['Herring gull'])
            box = tuple(int(x * side) for x, side in zip(region, size * 2))
            for scene in (book, gallery):
                change = ImageChops.difference(scene.resize(size), sky.resize(size)).convert('L')
                assert sum(change.crop(box).histogram()[36:]) > 20
        elif passage == 532:
            # At rest the game draws two separate silhouettes over the open sky.
            with Image.open(picture) as still:
                road = still.convert('RGB')
            size = (194, 81)
            delta = ImageChops.difference(lane.resize(size), road.resize(size)).convert('L')
            assert ImageStat.Stat(delta).rms[0] < 12
            size = (340, 142)
            for scene in (lane, road):
                dark = ImageChops.subtract(empty.resize(size), scene.resize(size)).convert('L')
                for region in ((261, 18, 290, 27), (304, 28, 325, 36)):
                    assert sum(dark.crop(region).histogram()[28:]) >= 5
        else:
            assert picture.read_bytes() in pictures[passage], key
        earlier, updated = section.locator('img').all()
        decode_pictures()
        assert page.evaluate('Array.from(document.images).every(i => i.alt && i.src === i.parentNode.href)')
        assert earlier.evaluate('i => i.src') == SITE + directory + f'earlier-{stem}.webp'
        assert updated.evaluate('i => i.src') == SITE + base + '.webp'
        before = earlier.get_attribute('alt').removeprefix('Earlier illustration. ')
        after = updated.get_attribute('alt').removeprefix('Updated illustration. ')
        assert before and after and before != after, key
        button = section.locator('.motion-switch')
        if passage in (540, 543, 541):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            title, date, words = {
                540: ('A winter petition', 'Port Hood, Cape Breton · winter 1920', ('Senate', 'pencil', 'army nurse')),
                543: ('Who will speak next?', 'Antigonish · spring 1920', ('shopkeeper', 'Mabou', 'English', 'Gaelic')),
                541: ('The Petition of 1920', 'Port Hood, Cape Breton · 1921', ('extra subject', 'nursing cap', 'who wrote')),
            }[passage]
            assert section.locator('h2').inner_text() == title
            assert label.inner_text() == f'{date} · Passage {passage}'
            assert after == petition_descriptions[passage] and 'Veil' in after and 'wartime service' in after
            note = page.locator('#plates .note').inner_text()
            assert all(word in note for word in ('Veil', *words))
            assert (earlier.evaluate('i => [i.naturalWidth,i.naturalHeight]') == list((270, 112))
                    and updated.evaluate('i => [i.naturalWidth,i.naturalHeight]') == [1942, 809])
            assert earlier.evaluate('i => i.clientWidth <= i.naturalWidth')
            if earlier.evaluate('i => i.naturalWidth') < 1942:
                assert 'phone view' in note and 'pixels' in note
            for path in (ROOT / (directory + f'earlier-{passage}.webp'), picture):
                with Image.open(path) as still:
                    size = (1942, 809) if path == picture else (270, 112)
                    assert still.size == size and still.n_frames == 1
            if passage == 541:
                assert 'fàilte' in after and 'blackboard' in before
                assert section.locator('.note').count() == 1
            if passage != 540:
                assert not page.locator('.motion-switch, video, audio').count()
                page.emulate_media(reduced_motion='no-preference')
                assert not section.evaluate('s => s.getAnimations({subtree:true}).length')
                assert section.locator('a').evaluate_all('a => a.map(i => i.href)') == [
                    SITE + directory + f'earlier-{passage}.webp', SITE + base + '.webp']
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.emulate_media(reduced_motion='reduce')
                print(width, key, passage, 'still comparisons and full-size links passed', flush=True)
                continue
        if passage == 504:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary at school'
            assert section.locator('h2').inner_text() == 'The school at Port Hood'
            assert label.inner_text() == 'Port Hood · about 1900 · Passage 504'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Gaelic', 'slate', 'teacher', 'shamed'))
            assert 'three desks' in before
            assert all(word in after for word in ('Seven-year-old Mary', 'slate', 'teacher', 'boy'))
            for path in (ROOT / (directory + 'earlier-504.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
            # Return from a playing comparison. Both schoolroom pictures must stay still.
            assert not page.locator('.motion-switch, video, audio').count()
            page.emulate_media(reduced_motion='no-preference')
            for control in ('#prev', '#next'):
                if phone:
                    page.locator(control).tap()
                else:
                    page.locator(control).press('Enter')
                if control == '#prev':
                    page.locator('.motion-switch[data-playing]').wait_for()
                    decode_pictures()
                    assert page.locator('#who').input_value() == 'mary-antigonish'
            section.wait_for()
            assert page.locator('#who').input_value() == key
            assert not page.locator('.motion-switch, video, audio').count()
            assert not section.evaluate('s => s.getAnimations({subtree:true}).length')
            assert section.locator('a').evaluate_all('links => links.map(a => a.href)') == [
                SITE + directory + 'earlier-504.webp', SITE + base + '.webp']
            assert updated.evaluate('async i => {await i.decode(); return i.src}') == SITE + base + '.webp'
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.emulate_media(reduced_motion='reduce')
            print(width, key, passage, 'schoolroom stills, return and full-size links passed', flush=True)
            continue
        if passage == 'sA1':
            assert section.locator('h2').inner_text() == 'The empty township'
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=angus'
            assert 'Three sheep' in before and 'pot' not in before
            assert all(word in after for word in ('sheep', 'cooking pot', 'open door', 'crops'))
            assert not button.count()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            print(width, key, passage, 'secret still and full-size links passed', flush=True)
            continue
        if (folder in ('spindle', 'clachan') or passage in (*ANGUS_RECORDINGS, 215, 502, 503, 505, 506, 507, 508, 509, 510, 511, 'sM1', 512, 513, 514, 515, 516, 'sM2', 517, 518, 519, 521, 522, 523, 524, 542, 525, 526, 527, 528, 535, 529, 530, 534, 531, 532, 533, 540)
                or passage in VOYAGE_RECORDINGS):
            assert button.get_attribute('aria-label') == 'Play animation for ' + section.locator('h2').inner_text()
        if phone:
            button.tap()
        else:
            button.press('Enter')
        link = updated.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        version = ''
        if passage in (7, 8):
            version = '?v=20261222-hector'
        elif passage in (9, 10, 11):
            version = '?v=20261222-choices'
        elif passage == 215:
            version = '?v=20261222-milling-light'
        assert link == SITE + base + '-motion.webp' + version
        assert updated.get_attribute('alt').removeprefix('Updated illustration. ').startswith(after + ' ')
        if folder == 'spindle':
            description = updated.get_attribute('alt').lower()
            assert ('sparks' if passage == 55 else 'smoke') in description
        if folder == 'clachan':
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert ('smoke' if passage == 3 else 'gulls') in description
            assert button.get_attribute('aria-label') == 'Show still for ' + section.locator('h2').inner_text()
        if passage in VOYAGE_RECORDINGS:
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            details = {
                7: ('gulls', 'whitecaps'), 8: ('candle', 'beam'), 9: ('birds', 'waves'),
                10: ('drop', 'lantern'), 11: ('candle', 'beam'),
            }
            for detail in details[passage]:
                assert detail in description
            assert button.get_attribute('aria-label') == 'Show still for ' + section.locator('h2').inner_text()
        if passage in (*ANGUS_RECORDINGS, 215):
            route = 'milling-table/#character=angus' if passage != 215 else 'milling-table/'
            assert page.locator('#start').evaluate('a => a.href') == SITE + route
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            if passage == 202:
                assert 'netting needle' in after and 'Grandfather' in after and 'Angus' in after
                assert all(word in description for word in ('peat fire', 'embers', 'smoke'))
            elif passage == 203:
                assert 'deer' in before and 'deer' not in after
                assert 'sits' in after and 'ship' in after
                assert all(word in description for word in ('gull', 'mist', 'water', 'magnifying glass'))
            elif passage == 204:
                assert all(name in after for name in ('Angus', 'Effie', 'Donald'))
                assert all(word in description for word in ('smoke', 'flames', 'embers'))
            elif passage == 205:
                assert 'dog' not in before and 'gull' in before
                assert all(word in after for word in ('Effie', 'Angus', 'dog', 'rowboat', 'two ships'))
                assert 'gull' not in after and all(word in description for word in ('gull', 'water', 'foam'))
            elif passage == 206:
                assert 'whale' in before and 'string' not in before
                assert all(word in after for word in ('Angus', 'Effie', 'Grandfather', 'Mother', 'string', 'whale'))
                assert all(word in description for word in ('whale', 'mist', 'crests'))
            elif passage == 208:
                assert 'pot' in before and 'Donald' not in before
                assert all(word in after for word in ('Donald', 'cousin', 'Father', 'Mother', 'Effie', 'Angus', 'blanket'))
                assert all(word in description for word in ('flames', 'stones', 'embers'))
            elif passage == 209:
                assert 'fox' in before and 'brook' not in before
                assert all(word in after for word in ('Mother', 'stone', 'Angus', 'Father', 'pole', 'Effie', 'moss', 'brook', 'fox'))
                assert all(word in description for word in ('leaves', 'ripples', 'brook'))
            elif passage == 210:
                assert 'stands' in before and 'axe' in before
                assert all(word in after for word in ('Lachlan', 'grin', 'Angus', 'both hands', 'axe', 'stump', 'Snow'))
                assert all(word in description for word in ('smoke', 'chimney', 'brook', 'both sides'))
            elif passage == 211:
                assert 'Two figures' in before and 'boat' in before
                assert all(word in after for word in ('Angus', 'butter', 'Mother', 'Landry', 'cod', 'Acadian', 'rope', 'silver fish'))
                assert all(word in description for word in ('glints', 'water', 'foam', 'shore'))
            elif passage == 212:
                assert 'eagle' in before and 'eagle' not in after
                assert all(word in after for word in ('Mi’kmaw boy', 'ash', 'brook', 'Angus', 'sister', 'woman', 'basket', 'canoe'))
                assert all(word in description for word in ('eagle', 'lake', 'brook', 'glints'))
            elif passage == 213:
                assert section.locator('h2').inner_text() == 'The long board'
                assert 'bird flies' in before and 'trestles' in before
                assert all(word in after for word in ('Angus', 'plane', 'shaving', 'Lachlan', 'sing',
                                                      'Mother', 'Effie', 'folded cloth', 'chickadee'))
                assert all(word in description for word in ('smoke', 'chimney', 'leaf', 'chickadee'))
            elif passage == 214:
                assert 'otter' in before and 'otter' not in after
                assert all(word in after for word in ('Mi’kmaw boy', 'three fingers', 'basket', 'Angus', 'knife', 'woman', 'splints', 'canoe'))
                assert all(word in description for word in ('otter', 'canoe', 'ripples', 'lake'))
            elif passage == 216:
                assert section.locator('h2').inner_text() == 'Close to the floor'
                assert 'Five figures' in before and 'board leans' in before
                assert all(word in after for word in ('older woman', 'foot', 'fiddler', 'Angus', 'toe',
                                                      'claps', 'two men', 'Effie sleeps', 'under the board'))
                assert all(word in description for word in ('hearth', 'floorboards', 'lantern'))
            elif passage == 217:
                assert section.locator('h2').inner_text() == 'Two crossings at a wedding'
                assert 'guests at a neighbour’s wedding' in page.locator('#plates > .note').inner_text()
                assert 'row of flags' in before and 'girl stands' in before
                assert all(word in after for word in ('Kate', 'Angus', 'shake hands', 'speaks', 'listens',
                                                      'thread', 'wool', 'fiddler', 'man in green', 'girl'))
                assert all(word in description for word in ('sparks', 'coals', 'floor'))
            elif passage == 218:
                assert section.locator('h2').inner_text() == 'The first winter'
                assert 'Gaelic Bible' in page.locator('#plates > .note').inner_text()
                assert 'window' in before and 'red cloth' in before
                assert all(word in after for word in ('Kate and Angus sing', 'wool', 'spinning wheel',
                                                      'treadle', 'wet cloth', 'both hands', 'spindle', 'book'))
                assert all(word in description for word in ('snow', 'flames', 'floor'))
            elif passage == 219:
                assert section.locator('h2').inner_text() == 'Who helped'
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('Piktuk', 'Mi’kmaw girl', 'her name', 'We’koqma’q', 'boy'))
                assert 'Two children stand' in before and 'bench' in before
                assert all(word in after for word in ('shoulder', 'Kate', 'open hand', 'Angus',
                                                      'listen', 'second child', 'barred owl'))
                assert all(word in description for word in ('owl', 'glides', 'smoke', 'window'))
            elif passage == 220:
                assert section.locator('h2').inner_text() == 'After the rain'
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('three children', 'relief meal', 'clearings',
                                                     'We’koqma’q', 'exchange'))
                assert 'two rows' in before and 'log house' in before
                assert all(word in after for word in ('Angus', 'potato', 'Kate', 'blackened', 'log house'))
                assert all(word in description for word in ('birds', 'mist', 'smoke'))
            elif passage == 222:
                assert section.locator('h2').inner_text() == 'The meal in the barrel'
                assert 'Winter 1847' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('We’koqma’q', '212', 'thirties', 'two rabbits',
                                                     'oatmeal', 'hunting grounds', 'settlers'))
                assert 'Four people' in before and 'table' in before
                assert all(word in after for word in ('Mi’kmaw man', 'two tied parcels', 'Angus',
                                                      'Kate', 'scoop', 'bag', 'child', 'stumps'))
                assert all(word in description for word in ('snow', 'flames', 'pot', 'stones'))
            elif passage == 223:
                assert section.locator('h2').inner_text() == 'The board against the wall'
                assert 'We’koqma’q' in label.inner_text() and '1851' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('213', '215', 'neighbours', 'board'))
                assert 'Four people' in before and 'white hare' in before
                assert all(word in after for word in ('Kate', 'Angus', 'milling board', 'girl waves',
                                                      'bundle', 'two neighbours', 'cart', 'brown hare'))
                assert all(word in description for word in ('birds', 'cloud', 'hare', 'ears'))
            elif passage == 224:
                assert section.locator('h2').inner_text() == 'The unsigned petition'
                assert 'Whycocomagh' in label.inner_text() and '1855' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('refuse', 'speak against', 'go home', 'imagined',
                                                     '1855', 'Mi’kmaq', 'We’koqma’q', '1856', 'sell half'))
                assert 'Two rows' in before and 'log wall' in before
                assert all(word in after for word in ('neighbour', 'his petition', 'pen', 'Angus',
                                                      'knee', 'bench', 'linen cap'))
                assert all(word in description for word in ('flames', 'desk', 'window', 'ink bottle'))
            elif passage == 225:
                assert section.locator('h2').inner_text() == 'That is why'
                assert 'Whycocomagh' in label.inner_text() and '1855' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('refuses to sign', 'imagined', 'neighbour',
                                                     'Mi’kmaq', 'We’koqma’q', 'petitioned', 'missing'))
                assert 'one hand raised' in before and 'six people' in before
                assert all(word in after for word in ('Angus', 'open door', 'coat pockets',
                                                      'neighbour', 'desk', 'paper and pen'))
                assert all(word in description for word in ('flames', 'desk', 'wall', 'wood'))
            elif passage == 226:
                assert section.locator('h2').inner_text() == 'Standing to speak'
                assert 'Whycocomagh' in label.inner_text() and '1855' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('neighbour’s petition', 'imagined', 'Mi’kmaq',
                                                     'We’koqma’q', 'petitioned', 'gate', 'witness'))
                assert 'Five men' in before and 'walking stick' in before
                assert all(word in after for word in ('Angus stands', 'bench', 'palm up',
                                                      'linen cap', 'walking stick'))
                assert all(word in description for word in ('flames', 'desk', 'wall', 'wood'))
            elif passage == 227:
                assert section.locator('h2').inner_text() == 'The road in the dark'
                assert 'Whycocomagh' in label.inner_text() and '1855' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('Mi’kmaq', 'We’koqma’q', 'petitioned', 'imagined',
                                                     'says nothing', 'without his name', 'Kate', 'spins'))
                assert 'feet apart' in before and 'lantern' in before
                assert all(word in after for word in ('Angus walks alone', 'both hands', 'coat pockets',
                                                      'candle lantern', 'road', 'lake'))
                assert all(word in description for word in ('flame', 'road', 'stars', 'spruce'))
            elif passage == 240:
                assert page.locator('#who option:checked').inner_text() == 'Angus and Kate as grandparents'
                assert section.locator('h2').inner_text() == 'Whose Are We?'
                assert 'The back land' in label.inner_text() and '1860s' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('Gaelic', 'Kate', 'Sundays', 'Angus', 'Mi’kmaw', 'We’koqma’q'))
                assert 'stand in a row' in before and 'sheep' in before
                assert all(word in after for word in ('Kate', 'Angus', 'log house', 'book', 'grandchild', 'lake'))
                assert 'gull' not in after and all(word in description for word in ('gull', 'lake', 'grass'))
            elif passage == 241:
                assert page.locator('#who option:checked').inner_text() == 'Angus writes as a witness'
                assert section.locator('h2').inner_text() == 'The Petition'
                assert 'The log house' in label.inner_text() and '1855' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('We’koqma’q', 'already petitioned', 'Mi’kmaw man',
                                                      'English', 'Kate', 'spelling', 'witness', 'Halifax'))
                assert 'stool' in before and 'pot' in before
                assert all(word in after for word in ('Angus', 'letter', 'pen', 'ink bottle', 'brogues'))
                assert all(word in description for word in ('lamp flame', 'table', 'fire'))
            elif passage == 242:
                assert section.locator('h2').inner_text() == 'Back Land'
                assert 'Whycocomagh' in label.inner_text() and 'Many years later' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('Mi’kmaq', 'We’koqma’q', 'grandson', 'Rùm',
                                                     'stayed silent', 'schoolhouse'))
                assert 'Angus stands' in before and 'red fox' in before
                assert all(word in after for word in ('sits alone', 'stone', 'walking stick', 'lake',
                                                      'log house', 'barn', 'red fox'))
                assert all(word in description for word in ('birds', 'cloud', 'grass'))
            elif passage == 245:
                assert page.locator('#who option:checked').inner_text() == 'Angus in the Codroy Valley'
                assert section.locator('h2').inner_text() == 'Across the Strait'
                assert 'The Codroy Valley, Newfoundland' in label.inner_text() and '1852' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('milling board', '223', 'Kate’s spindle', 'Angus carry',
                                                     'Mi’kmaw accounts', 'before this family arrived'))
                assert 'stand in a row' in before and 'eagle' in before
                assert all(word in after for word in ('Kate', 'spindle', 'girl', 'Angus', 'sack', 'bundle', 'ship'))
                assert 'eagle' not in after and all(word in description for word in ('eagle', 'water'))
            elif passage == 246:
                assert page.locator('#who option:checked').inner_text() == 'Angus, Kate and Lachlan'
                assert section.locator('h2').inner_text() == 'Letters from Boston'
                assert 'The log house, Unama’ki' in label.inner_text() and '1852' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('Lachlan', 'Kate’s hand', 'English', 'twice'))
                assert all(word in before for word in ('backs', 'bundle', 'doorway'))
                assert all(word in after for word in ('Lachlan', 'bundle', 'Kate', 'sleeve', 'Angus', 'path'))
                assert all(word in description for word in ('leaves', 'shade', 'path'))
            elif passage == 247:
                assert page.locator('#who option:checked').inner_text() == 'Angus in the lumber camp'
                assert section.locator('h2').inner_text() == 'Money in Your Boot'
                assert 'A lumber camp in the woods' in label.inner_text() and 'Winter 1832' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('cord', 'brothers from We’koqma’q', 'pay', 'Angus'))
                assert all(word in before for word in ('stand in a row', 'axe', 'branch', 'chickadee'))
                assert all(word in after for word in ('brothers', 'cord', 'log', 'Angus', 'branch', 'notch'))
                assert 'chickadee' not in after
                assert all(word in description for word in ('snow', 'smoke', 'chickadee', 'stump'))
            elif passage == 248:
                assert page.locator('#who option:checked').inner_text() == 'Angus and his father in 1856'
                assert section.locator('h2').inner_text() == 'The Milling Board'
                assert 'The back land' in label.inner_text() and 'Fall 1856' in label.inner_text()
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('Lachlan', 'Angus', '213', '215', 'song'))
                assert all(word in before for word in ('row', 'red cloth', 'children'))
                assert all(word in after for word in ('Lachlan', 'Angus', 'Kate', 'wool'))
                assert all(word in description for word in ('flame', 'light'))
            elif passage == 'sA2':
                assert section.locator('h2').inner_text() == 'The basket maker’s work'
                assert 'stands by the lake' in before and 'girl in red' in before
                assert all(word in after for word in ('Mi’kmaw basket maker', 'black ash', 'hands',
                                                      'girl watches', 'splints', 'log', 'birchbark home'))
                assert all(word in description for word in ('glints', 'lake', 'ripples'))
            else:
                assert all(word in description for word in ('candle', 'log wall', 'pine board'))
            assert button.get_attribute('aria-label') == 'Show still for ' + section.locator('h2').inner_text()
        if passage == 502:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary in Port Hood'
            assert section.locator('h2').inner_text() == 'The district nurse'
            assert 'Port Hood' in label.inner_text() and 'spring 1916' in label.inner_text()
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mary', 'Cape Breton', 'mother', 'families'))
            assert 'white veil' in before and 'blue dress' in before
            assert all(word in after for word in ('hat', 'nursing bag', 'mother', 'gate'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('gull', 'bird', 'cloud', 'glints', 'waves'))
            assert button.get_attribute('aria-label') == 'Show still for The district nurse'
        if passage == 503:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary in Antigonish'
            assert section.locator('h2').inner_text() == 'No. 9 Stationary Hospital'
            assert 'Antigonish' in label.inner_text() and 'March 1916' in label.inner_text()
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Glace Bay', 'Sadie MacIsaac', 'imagined', 'uniform', '520'))
            assert all(word in before for word in ('blue dresses', 'white veils', 'flat cap'))
            assert all(word in after for word in ('Mary', 'bare hand', 'matron', 'coats', 'paper', 'brick building'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert 'birds' in description and 'cloud' in description
            assert button.get_attribute('aria-label') == 'Show still for No. 9 Stationary Hospital'
        if passage == 505:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary at the station'
            assert section.locator('h2').inner_text() == 'Antigonish station'
            assert label.inner_text() == 'Antigonish · spring 1916 · Passage 505'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Port Hood', 'hands', 'last night'))
            assert all(word in before for word in ('white veils', 'soldier', 'train'))
            assert all(word in after for word in ('Mary', 'mother', 'hand', 'matron', 'sandwich', 'band'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('smoke', 'bird', 'cloud'))
            assert button.get_attribute('aria-label') == 'Show still for Antigonish station'
            for path in (ROOT / (directory + 'earlier-505.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 506:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary reads a letter'
            assert section.locator('h2').inner_text() == 'John’s letter'
            assert label.inner_text() == 'Halifax · 1916 · Passage 506'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Gaelic', 'English', 'John and Émile', 'teach each other'))
            assert all(word in before for word in ('stamp', 'flap', 'envelope'))
            assert all(word in after for word in ('folds', 'letter', 'envelope', 'hat'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert 'dust' in description
            assert button.get_attribute('aria-label') == 'Show still for John’s letter'
            for path in (ROOT / (directory + 'earlier-506.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 507:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary at the market'
            assert section.locator('h2').inner_text() == 'The price of a basket'
            assert label.inner_text() == 'Halifax · May 1916 · Passage 507'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mi’kmaw', 'ash-splint', 'daughter', 'price', 'change'))
            assert all(word in before for word in ('room', 'veil', 'baskets'))
            assert all(word in after for word in ('Mary', 'coin', 'lidded basket', 'mother'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert 'gull' in description and 'cloud' in description
            assert button.get_attribute('aria-label') == 'Show still for The price of a basket'
            for path in (ROOT / (directory + 'earlier-507.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 508:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary at sea'
            assert section.locator('h2').inner_text() == 'Aboard Missinabie'
            assert label.inner_text() == 'Atlantic Ocean · June 1916 · Passage 508'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('older nurse', 'Margaret Macdonald', 'Gaelic', 'schoolroom'))
            assert all(word in before for word in ('nurses', 'soldier', 'funnels'))
            assert all(word in after for word in ('Mary', 'older nurse', 'Sadie MacIsaac', 'soldier', 'rail'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('gull', 'cloud', 'whitecaps'))
            assert button.get_attribute('aria-label') == 'Show still for Aboard Missinabie'
            for path in (ROOT / (directory + 'earlier-508.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 509:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary in London'
            assert section.locator('h2').inner_text() == 'London in the rain'
            assert label.inner_text() == 'London · summer 1916 · Passage 509'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mary', 'dressing', 'Some of the nurses', 'home'))
            assert all(word in before for word in ('Two nurses', 'veils', 'blackbird', 'horse'))
            assert all(word in after for word in ('Mary', 'apron', 'book', 'blackbird', 'driver', 'horse', 'cart'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('rain', 'ripples'))
            assert button.get_attribute('aria-label') == 'Show still for London in the rain'
            for path in (ROOT / (directory + 'earlier-509.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 510:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary at Bramshott'
            assert section.locator('h2').inner_text() == 'The ward at Bramshott'
            assert label.inner_text() == 'Bramshott, England · winter 1916–17 · Passage 510'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mary', 'influenza', 'Gaelic', 'home'))
            assert all(word in before for word in ('nurse', 'veil', 'letter', 'stove'))
            assert all(word in after for word in ('Mary', 'pencil', 'chart', 'letter', 'beds', 'stove'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('drops', 'windowpanes', 'coals'))
            assert button.get_attribute('aria-label') == 'Show still for The ward at Bramshott'
            for path in (ROOT / (directory + 'earlier-510.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 511:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary and John'
            assert section.locator('h2').inner_text() == 'Beside John'
            assert label.inner_text() == 'Bramshott, England · January 1917 · Passage 511'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mary', 'John', 'Gaelic', 'cows', 'hands'))
            assert all(word in before for word in ('nurse', 'chart', 'lamp', 'beds'))
            assert all(word in after for word in ('Mary', 'brother John', 'hand', 'windows'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('drops', 'glass', 'two windows'))
            assert button.get_attribute('aria-label') == 'Show still for Beside John'
            for path in (ROOT / (directory + 'earlier-511.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 'sM1':
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary · A secret location'
            assert section.locator('h2').inner_text() == 'Witley Camp'
            assert label.inner_text() == 'Secret location · Passage 511'
            assert all(word in before for word in ('Mary', 'John', 'huts'))
            assert after == camp_description and all(word in after for word in ('Émile', 'Mary', 'John'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('birds', 'cloud', 'rain', 'puddle'))
            assert button.get_attribute('aria-label') == 'Show still for Witley Camp'
            for path in (ROOT / (directory + 'earlier-sM1.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 512:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary · John’s question'
            assert section.locator('h2').inner_text() == 'John’s question'
            assert label.inner_text() == 'Bramshott, England · January 1917 · Passage 512'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mary', 'John', 'friends', 'Gaelic'))
            assert all(word in before for word in ('soldier', 'nurse', 'veil', 'lamp'))
            assert after == question_description and all(word in after for word in ('John', 'Mary', 'ceiling'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('cloud', 'moon', 'drops', 'windows'))
            assert button.get_attribute('aria-label') == 'Show still for John’s question'
            for path in (ROOT / (directory + 'earlier-512.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 513:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary · Ten minutes'
            assert section.locator('h2').inner_text() == 'Ten minutes'
            assert label.inner_text() == 'Bramshott, England · January 1917 · Passage 513'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mary', 'Mabou', 'Gaelic', 'joins in'))
            assert all(word in before for word in ('daylight', 'nurse', 'letter', 'soldier'))
            assert after == ten_minutes_description
            assert all(word in after for word in ('night', 'Mary', 'Mabou', 'Gaelic', 'Two beds'))
            assert not any(word in after for word in ('letter', 'John', 'riddle'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('rain', 'windows', 'stove', 'floor'))
            assert button.get_attribute('aria-label') == 'Show still for Ten minutes'
            for path in (ROOT / (directory + 'earlier-513.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 514:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary · News from France'
            assert section.locator('h2').inner_text() == 'News from France'
            assert label.inner_text() == 'Bramshott, England · April 1917 · Passage 514'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Port Hood', 'Mary', 'France', 'newspaper'))
            assert all(word in before for word in ('Mary', 'nurse', 'soldier', 'huts'))
            assert after == news_description
            assert all(word in after for word in ('Mary', 'newspaper', 'soldier'))
            assert 'blackbird' not in after.lower()
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('blackbird', 'cloud', 'puddles'))
            assert button.get_attribute('aria-label') == 'Show still for News from France'
            for path in (ROOT / (directory + 'earlier-514.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 515:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary · Every name'
            assert section.locator('h2').inner_text() == 'Every name'
            assert label.inner_text() == 'Bramshott, England · April 1917 · Passage 515'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mary', 'school', 'hospital', 'Émile', 'Basile'))
            assert all(word in before for word in ('newspaper', 'table', 'cap'))
            assert after == list_description
            assert all(word in after for word in ('Mary', 'veil', 'finger', 'newspaper'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('dust', 'window'))
            assert button.get_attribute('aria-label') == 'Show still for Every name'
            for path in (ROOT / (directory + 'earlier-515.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage in (516, 'sM2'):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            if passage == 516:
                title = 'A letter in Gaelic'
                assert page.locator('#who option:checked').inner_text() == 'Mary · A letter in Gaelic'
                assert label.inner_text() == 'Bramshott, England · April 1917 · Passage 516'
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('Mary', 'mother', 'Gaelic', 'English', 'sounds'))
                assert all(word in before for word in ('letter', 'inkwell', 'strokes'))
                assert all(word in after for word in ('Mary', 'pen', 'letter'))
            else:
                title = 'The songbook'
                assert label.inner_text() == 'Secret location · Passage 516'
                assert all(word in before for word in ('songbook', 'cap'))
                assert all(word in after for word in ('songbook', 'veil'))
            assert section.locator('h2').inner_text() == title
            assert after == letter_descriptions[passage]
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('dust', 'lamp', 'wood'))
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            for path in (ROOT / (directory + f'earlier-{stem}.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage in (517, 518):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            note = page.locator('#plates > .note').inner_text()
            if passage == 517:
                title, date = 'The vote', 'autumn 1917'
                assert all(word in note for word in ('Mary', 'federal election', 'choice'))
                assert all(word in before for word in ('beds', 'three closed packing cases'))
                assert all(word in after for word in ('Mary', 'linen', 'stripped beds'))
                movement = ('dust', 'glass', 'floor')
            else:
                title, date = 'News from Halifax', 'December 1917'
                assert all(word in note for word in ('Mary', 'change', 'market'))
                assert all(word in before for word in ('telegram', 'dark band'))
                assert all(word in after for word in ('telegram', 'newspaper', 'Halifax'))
                movement = ('dust', 'reflection', 'wood')
            assert page.locator('#who option:checked').inner_text() == 'Mary · ' + title
            assert label.inner_text() == f'Bramshott, England · {date} · Passage {passage}'
            assert section.locator('h2').inner_text() == title
            assert after == vote_descriptions[passage]
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in movement)
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            for path in (ROOT / (directory + f'earlier-{stem}.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage in (519, 521):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            note = page.locator('#plates > .note').inner_text()
            if passage == 519:
                title, date = 'The boots', 'Longuenesse, France · January 1918'
                assert all(word in note for word in ('Mary', 'mud', 'Red Ensign', 'red cross'))
                assert all(word in before for word in ('soldier', 'four tents', 'red cross'))
                assert all(word in after for word in ('Mary', 'soldier', 'board', 'Red Ensign', 'Union flag'))
                movement = ('snow', 'ripples')
            else:
                title, date = 'The searchlights', 'Étaples, France · May 1918'
                assert all(word in note for word in ('Mary', 'patients', 'imagined'))
                assert all(word in before for word in ('Three beams', 'six dark tents'))
                assert all(word in after for word in ('tents', 'searchlights', 'night sky'))
                movement = ('sweep', 'clouds', 'stars')
            assert page.locator('#who option:checked').inner_text() == 'Mary · ' + title
            assert label.inner_text() == f'{date} · Passage {passage}'
            assert section.locator('h2').inner_text() == title
            assert after == france_descriptions[passage]
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in movement)
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            for path in (ROOT / (directory + f'earlier-{stem}.webp'), picture):
                with Image.open(path) as still:
                    expected_height = 810 if passage == 519 and path == picture else 809
                    assert still.size == (1942, expected_height) and still.n_frames == 1
        if passage in (522, 523):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            note = page.locator('#plates > .note').inner_text()
            if passage == 522:
                title = 'Frank’s joke'
                assert all(word in note for word in ('Mary', 'Frank', 'joke'))
                assert all(word in before for word in ('third man', 'Three charts'))
                assert all(word in after for word in ('Mary', 'Frank', 'hand', 'laughing', 'rests'))
            else:
                title = 'Two thank-yous'
                assert all(word in note for word in ('Mary', 'Frank', 'teach', 'pillow'))
                assert all(word in before for word in ('Mary', 'Frank', 'pillow'))
                assert all(word in after for word in ('Mary', 'Frank', 'teaches', 'holds a pillow'))
            assert page.locator('#who option:checked').inner_text() == 'Mary · ' + title
            assert label.inner_text() == f'Étaples, France · June 1918 · Passage {passage}'
            assert section.locator('h2').inner_text() == title
            assert after == france_descriptions[passage]
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('daylight', 'window', 'dust'))
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            for path in (ROOT / (directory + f'earlier-{stem}.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage in (524, 542):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            if passage == 524:
                title = 'Frank on home'
                place = 'Summer 1918'
                note = page.locator('#plates > .note').inner_text()
                assert all(word in note for word in ('Mary', 'Frank', 'Fisher’s Grant', 'government'))
                assert all(word in before for word in ('Mary', 'Frank', 'chair', 'two beds'))
                assert all(word in after for word in ('Mary', 'Frank', 'window', 'blue blanket', 'closed book'))
                assert page.locator('#who option:checked').inner_text() == 'Mary · ' + title
            else:
                title = 'Who Helped'
                place = 'End of summer 1918'
                assert all(word in before for word in ('Mary', 'Frank', 'pillow'))
                assert all(word in after for word in ('Mary', 'Frank', 'one hand open', 'listening'))
                assert page.locator('#who option:checked').inner_text() == 'Mary · A hidden ending'
            assert label.inner_text() == f'Étaples, France · {place} · Passage {passage}'
            assert section.locator('h2').inner_text() == title
            assert after == france_descriptions[passage]
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('light', 'window', 'dust'))
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            for path in (ROOT / (directory + f'earlier-{stem}.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 525:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary · The Armistice'
            assert section.locator('h2').inner_text() == 'Armistice day at Étaples'
            assert label.inner_text() == 'Étaples, France · November 11, 1918 · Passage 525'
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('Mary', 'apron', 'bells', 'work'))
            assert before == 'Mary stands with a fellow nurse under strings of flags in Étaples. A soldier waves nearby.'
            assert after == france_descriptions[passage]
            assert all(word in after for word in ('Mary', 'apron', 'lane', 'fellow nurse', 'waves', 'listening'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after).lower()
            assert all(word in description for word in ('birds', 'flags', 'cloud'))
            assert button.get_attribute('aria-label') == 'Show still for Armistice day at Étaples'
            for path in (ROOT / (directory + 'earlier-525.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage in (526, 527):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            note = page.locator('#plates > .note').inner_text()
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after)
            assert after == returns[passage][0]
            assert all(word in description for word in ('Herring gull', 'flock', 'cloud'))
            if passage == 526:
                title = 'Between the hospital huts'
                assert page.locator('#who option:checked').inner_text() == 'Mary · Camiers'
                assert label.inner_text() == 'Camiers, France · spring 1919 · Passage 526'
                assert all(word in note for word in ('huts', 'hospital', 'Mary', 'Armistice'))
                assert before == 'Nurses walking between hospital huts in a sandy field near the sea in spring'
                assert all(word in after for word in ('Mary', 'paper', 'huts', 'nurse', 'sheets', 'sea'))
            else:
                title = 'Home in Port Hood'
                assert page.locator('#who option:checked').inner_text() == 'Mary · Homecoming'
                assert label.inner_text() == 'Port Hood, Cape Breton · summer 1919 · Passage 527'
                assert all(word in note for word in ('Mother', 'hands', 'Mary', 'language', 'three paths'))
                assert before == 'At the door in Port Hood, Mary’s mother cups her cheek. John stands beside them with his cane.'
                assert all(word in after for word in ('Mary', 'John', 'cane'))
                assert 'shimmers' in description and 'waves' in description
            assert section.locator('h2').inner_text() == title
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            for path in (ROOT / (directory + f'earlier-{passage}.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage in (528, 535):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == f'Mary · Ending {passage}'
            assert after == road_descriptions[passage]
            assert all(word in before and word in after for word in ('road', 'Mary', 'child', 'hand', 'car', 'bag'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after)
            assert all(word in description for word in ('Three birds', 'cloud', 'waves'))
            if passage == 528:
                title = 'Bluebird'
                assert label.inner_text() == 'Port Hood, Cape Breton · 1920s · Passage 528'
                assert 'looks up' in after and 'left' in description
            else:
                title = 'The Health Caravan'
                assert label.inner_text() == 'Nova Scotia · summer 1920 · Passage 535'
                assert 'leading Mary' in after and 'right' in description
            assert section.locator('h2').inner_text() == title
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            for path in (ROOT / (directory + f'earlier-{passage}.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 529:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary · Ending 529'
            assert section.locator('h2').inner_text() == 'The Boston States'
            assert label.inner_text() == 'Boston · 1921 · Passage 529'
            assert button.get_attribute('aria-label') == 'Show still for The Boston States'
            assert after == boston_description
            assert all(word in before and word in after for word in ('Mary', 'porter', 'cane', 'brick hospital'))
            assert 'blue dress' in before and 'white skirt' in after
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after)
            assert 'Three birds' in description and 'cloud' in description
            for path in (ROOT / (directory + 'earlier-529.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage in (530, 534):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert not page.locator('#plates details').count()
            title = 'The autumn rain' if passage == 530 else 'Mother’s best quilt'
            assert section.locator('h2').inner_text() == title
            season = 'autumn' if passage == 530 else 'winter'
            assert label.inner_text() == f'Port Hood, Cape Breton · {season} 1918 · Passage {passage}'
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            assert after == district_descriptions[passage]
            assert 'Mary' in before and 'civilian nurse' in after and 'Veil describes army dress' in after
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note for word in ('civilian', 'army nurses', 'Veil'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after)
            if passage == 530:
                assert 'umbrella' in before and 'white cloth' in note and 'lit window' in after
                assert all(word in description for word in ('Rain', 'puddles', 'waves'))
            else:
                assert 'folded quilt' in before and 'ribboned hat' in after
                assert '502' in note and 'Nursing in the flu looks ahead to autumn' in note
                assert all(word in description for word in ('Snow', 'cloud', 'waves'))
            for path in (ROOT / (directory + f'earlier-{passage}.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 531:
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert page.locator('#who option:checked').inner_text() == 'Mary · Ending 531'
            assert section.locator('h2').inner_text() == 'A pie at Port Hood'
            assert label.inner_text() == 'Port Hood, Cape Breton · summer 1919 · Passage 531'
            assert button.get_attribute('aria-label') == 'Show still for A pie at Port Hood'
            assert after == returns[531][0]
            assert all(word in before and word in after for word in ('Mary', 'John', 'child', 'pie', 'harbour'))
            assert all(word in after for word in ('both hands', 'civilian nurse', 'Veil describes army dress'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after)
            assert all(word in description for word in ('gull', 'distant birds', 'cloud', 'waves'))
            for path in (ROOT / (directory + 'earlier-531.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage in (532, 533):
            assert page.locator('#start').evaluate('a => a.href') == SITE + 'milling-table/#character=mary'
            assert not page.locator('#plates details').count()
            title = 'News from the telegraph office' if passage == 532 else 'A night in the Halifax ward'
            assert section.locator('h2').inner_text() == title
            place = 'Port Hood, Cape Breton' if passage == 532 else 'Halifax'
            assert label.inner_text() == f'{place} · December 1917 · Passage {passage}'
            assert button.get_attribute('aria-label') == 'Show still for ' + title
            assert after == news_descriptions[passage]
            note = page.locator('#plates > .note').inner_text()
            assert all(word in note and word in after for word in ('civilian', 'Officer', 'Veil', 'army nurse'))
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after)
            if passage == 532:
                assert 'road' in before and 'case' in after and 'coat and hat' in note
                assert all(word in description for word in ('gulls', 'cloud', 'waves'))
            else:
                assert 'ward' in before and 'boy' in after and 'sleeve' in after
                assert all(word in note for word in ('Gaelic', 'Wounded soldier', 'adult’s bed', 'label', 'military service'))
                assert all(word in description for word in ('lamp', 'stove', 'floorboards'))
            for path in (ROOT / (directory + f'earlier-{passage}.webp'), picture):
                with Image.open(path) as still:
                    assert still.size == (1942, 809) and still.n_frames == 1
        if passage == 540:
            description = updated.get_attribute('alt').removeprefix('Updated illustration. ' + after)
            assert all(word in description for word in ('Snow', 'drifts', 'cloud', 'waves'))
            assert updated.evaluate('i => i.clientWidth <= i.naturalWidth')
        if passage in (33, 50, 58):
            animal = 'moose' if passage == 33 else 'gull'
            assert animal not in after.lower()
            assert animal in updated.get_attribute('alt').lower()
        if passage in (58, 51):
            animal = 'lobster' if passage == 58 else 'beaver'
            assert animal in after.lower()
        if passage == 54:
            assert 'hare' in before.lower() and 'hare' in after.lower()
            assert 'wrist' in after.lower() and 'snowshoes' in after.lower()
        if passage in (*ANGUS_RECORDINGS, 215, 502, 503, 505, 506, 507, 508, 509, 510, 511, 'sM1', 512, 513, 514, 515, 516, 'sM2', 517, 518, 519, 521, 522, 523, 524, 542, 525, 526, 527, 528, 535, 529, 530, 534, 531, 532, 533, 540) or passage in KIRSTY_RECORDINGS:
            # Start with autoplay and then change the system setting mid-loop.
            page.emulate_media(reduced_motion='no-preference')
            page.reload()
            expand_spoiler(passage, section)
            section.locator('.motion-switch[data-playing]').wait_for()
            # A revealed spoiler starts loading after the page has finished loading.
            # Let the animation and the still each decode before switching away.
            decode_pictures()
            assert updated.evaluate('i => i.src === i.parentNode.href && i.src') == link
            page.emulate_media(reduced_motion='reduce')
            section.locator('.motion-switch:not([data-playing])').wait_for()
            decode_pictures()
            assert updated.evaluate('i => i.src === i.parentNode.href && i.src') == SITE + base + '.webp'
            assert updated.get_attribute('alt') == 'Updated illustration. ' + after
            # A failed animation must leave a working full-size still.
            page.route(link, lambda route: route.fulfill(content_type='image/webp', body=b''))
            page.reload()
            expand_spoiler(passage, section)
            decode_pictures()
            button.click()
            button.wait_for(state='detached')
            restored = updated.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
            assert restored == SITE + base + '.webp'
            page.unroute(link)
        if interview:
            last = page.locator('#plates section').last
            assert last.locator('h2').inner_text() == '3D interview'
            assert last.locator('.sub p').inner_text().endswith(f'Passage {interview}')
            assert last.locator('img').last.get_attribute('src') == f'plates/talk-{key}.webp'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        print(width, key, passage, 'painting, motion and full-size links passed', flush=True)
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    for number in (*ANGUS_RECORDINGS, 215, 502, 503, 505, 506, 507, 508, 509, 510, 511, 'sM1', 512, 513, 514, 515, 516, 'sM2', 517, 518, 519, 521, 522, 523, 524, 542, 525, 526, 527, 528, 535, 529, 530, 534, 531, 532, 533, 540, *KIRSTY_RECORDINGS):
        check_recording(number)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
