"""Workshop dead-fit cards for the three independent stock lighting branches."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"cad/suit"))
from paper import BOLD,INK,COOL,MIST,RULE,SOFT,W,Book


def field(book, y, label):
    book.txt(14,y,label,9.8,BOLD,INK)
    book.line(117,y+1,200,y+1,.25,RULE)


book=Book(HERE/"C1-Dead-fit.pdf","C1 lighting dead-fit cards","C1 / Stock lighting")
book.start("01 / Three branches","Assemble and trace",
           "Fit the printed parts with all power banks removed. The stock circuit has three separate support and disconnect points.")
for i,(title,body) in enumerate((
    ("Chest bib","USB bank → 300 mm Flux Belt → Dock 3 → 150 mm Belt → lower Meteor → 150 mm Belt → upper Meteor."),
    ("Left sleeve and palm","USB bank → 300 mm Flux Belt → Dock 3 → 300 mm Belt → left palm Meteor."),
    ("Right sleeve and palm","USB bank → 300 mm Flux Belt → Dock 3 → 300 mm Belt → right palm Meteor."),
)):
    y=56+i*26
    book.rect(13,y,W-26,22,MIST)
    book.txt(17,y+6,title,11,BOLD,COOL)
    book.para(17,y+13,body,W-34,9.8,4.8)
book.note(139,"Find the ends before seating the cable",
          "The two outer, arrowed sockets on each Dock 3 take the factory fork ends. Leave the three smaller central sockets and the far end of the final lamp unused.",23)
book.para(13,174,"Lay each service loop on its own soft carrier. Keep the first straight section at the molded plug free for service. "
          "Route the palm link with a broad relaxed bend across the wrist. Repeat both mark builds with the palm guard in place.",
          W-26,10.6,5.2)
book.para(13,202,"The passive chest shell surrounds the light path. It comes away from the entire powered bib. "
          "Keep the cords on the bib side of G53 and G54. Never lash a power lead to either release.",
          W-26,10.6,5.2)
book.note(224,"Inert until checked","Use the real stock cable on the loose bench fit. Keep all charging and lamp trials separate from the supported fitting.",21)

book.start("02 / Printed gauges","Prove service by hand",
           "These solid samples test spaces. The wide dummy head keys only into its separate inert bank coupon.")
book.rect(13,55,W-26,44,MIST)
book.txt(18,62,"Inert bank and dead USB head",10.8,BOLD,COOL)
book.rect(23,69,86,17,None,INK,.35)
book.rect(109,71,37,13,None,INK,.35)
book.line(151,78,181,78,.35,COOL)
book.poly([(178,75),(181,78),(178,81)],COOL,.35)
book.txt(37,80,"103 × 23 × 23 mm coupon",9,BOLD,INK)
book.txt(115,76,"Wide head",8.5,BOLD,INK)
book.txt(18,94,"Seated outer head check 22 × 14 mm with 42 mm projecting.",8.8,BOLD,SOFT)
instructions=(
("1. Dry seat both fixtures.","Install the dead bank in each C-Q01 tray and the Dock body coupon in each C-Q02 tray. Hold module bodies with the same removable textile keepers reserved for the actual build."),
("2. Open the service space.","Slip the dummy head into its own dummy slot. Hold the bank steady and pull the head by its body. Repeat using the grip envelope as a space reference. Free the bank and lift it out through the hand-opened pocket."),
("3. Test detachment.","Wear the unpowered mock-up with both wrist links and the loose bib service routes. Move the wrists through their comfortable travel with a helper. Peel the armor off the bib and keep the cable, bank and bib together."),
("4. Replace coupons with real stock.","Measure the real head, short end and strain-relief projection. Check both button access and straight physical USB removal. Give the actual ribbon a broad, untensioned path and repeat the same fitting on both shells."),
)
for i,(heading,body) in enumerate(instructions):
    y=112+i*33
    book.txt(13,y,heading,10.4,BOLD,COOL)
    book.para(13,y+6,body,W-26,9.7,4.7)
book.para(13,247,"The bend card has visual 4, 6, 8, and 10 mm arcs from left to right. Use it beside an unloaded mock-up. Its radii are layout references.",W-26,9,4.5,SOFT)

book.start("03 / Hold points","Record the actual fitting",
           "Measure in millimeters. Keep completed records local. Have a helper support the garment and remove the banks before charging.")
for i,line in enumerate((
    "USB head width / depth / thickness",
    "Strain relief projection and free bend",
    "Chest plug grip and button access",
    "Left plug grip and button access",
    "Right plug grip and button access",
    "Chest first Belt guided length / slack",
    "Chest interconnect guided length / slack",
    "Left wrist guided length and trial result",
    "Right wrist guided length and trial result",
    "Both marks, bank-free front and rear exit",
    "Small-load runtime and connector condition",
)):
    field(book,55+i*13,line)
book.note(204,"Chest go/no-go",
          "Keep chest power disconnected with the chest closed until the real bank can be isolated comfortably in the built suit. During a jam, release the armor immediately. Isolate power once the wearer is clear.",
          29)
book.para(13,242,"Complete the smallest single-lamp bench run using an undamaged matched set outside the suit. Record automatic shutoff, heat, flicker and runtime. Check both palm branches before wearing any power.",W-26,9,4.5,SOFT)
book.save()

# Include only these non-personal gauges, never the private fit export.
from zipfile import ZipFile, ZIP_DEFLATED
kit=[HERE/name for name in ("C1-Dead-fit.pdf","README.md","Dead-fit-gauges.3mf",
                           "Dead-fit.scad","Dead-fit-slice.json","Parts/Gauge-verification.json")]
items=sorted((HERE/"Parts").glob("*.stl"))
if len(items)!=6:
    raise ValueError("Rebuild the six inert test pieces before exporting the kit")
with ZipFile(HERE/"C1-Dead-fit-kit.zip","w",ZIP_DEFLATED) as bundle:
    for path in kit+items:
        bundle.write(path,path.relative_to(HERE))
