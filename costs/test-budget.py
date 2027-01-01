"""Independently reconcile the saved C1 workbook with the published aggregate inputs."""
from argparse import ArgumentParser
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from zipfile import ZipFile
import json
import re
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
XML={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
BANDS=("low","budget","high")
GROUPS=("common","mark43","mark46")
WEARABLE=("shirt","leggings","trainers","tpu-footwear-roll","tpu-footwear-energy",
          "tpu-lasts-roll","tpu-lasts-energy","gloves","textile-kit","soft-hip-belt",
          "carrier-cord","test-supplies")
CASES=(
    ("sharedBaseBothPanels",(1,1,1),1,"sharedSkins"),
    ("mark43Alone",(1,1,0),1,"single"),
    ("mark46Alone",(1,0,1),1,"single"),
    ("twoCompleteSets",(2,1,1),2,"twoSets"),
)


def D(value):
    return Decimal(str(value))


def ceil(value):
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def cost_check(model, catalog, parts):
    rates=catalog["assumptions"]
    data={row["id"]:row for row in catalog["lines"]}
    expected={}
    for key,marks,wearers,ship in CASES:
        totals=model["scenarios"][key]
        mass={}
        for color,color_groups in model["groupsByColor"].items():
            grams=sum(D(color_groups[group]["filamentGrams"])*n for group,n in zip(GROUPS,marks))
            grams+=sum(D(t["filamentGrams"])*t["copies"]*(wearers if t["scope"]=="wearer" else 1)
                       for t in model["testTickets"] if t["color"]==color)
            mass[color]=grams/1000
        rolls={color:ceil(kg*(1+D(rates["petgWasteRate"]))/D(rates["petgRollKg"])) for color,kg in mass.items()}
        assert rolls==totals["rollsByColor"],key
        seconds=sum(model["groups"][group]["estimatedSeconds"]*n for group,n in zip(GROUPS,marks))
        seconds+=sum(t["estimatedSeconds"]*t["copies"]*(wearers if t["scope"]=="wearer" else 1)
                     for t in model["testTickets"])
        hours=D(seconds)/3600
        energy=hours*D(rates["printAverageKw"])*D(rates["electricityUsdPerKwh"])
        assert abs(D(totals["printHours"])-hours)<D(.00001)
        assert abs(D(totals["filamentKg"])-sum(mass.values()))<D(.00001)
        assert abs(D(totals["printedEnergyUsd"])-energy)<D(.0051)

        materials=model["consumables"]["byMark"]
        lace,stitch,dots=[sum(materials[mark][field]*n for mark,n in zip(("Common","43","46"),marks))
                         for field in ("primary2mmPieces","overlay1mmPieces","softTabSets")]
        counts={"panel-lace-2mm":lace,"panel-stitch-1mm":ceil(D(stitch)/100),"soft-dots":ceil(D(dots)/140)}
        uplift=(1+D(rates["salesTaxRate"]))*(1+D(rates["contingencyRate"]))
        spare=1+D(rates["nonFilamentSpareRate"])
        options=[D(.9),D(1),D(1.3)]
        current=[]
        for i,band in enumerate(BANDS):
            wearable=Decimal(0)
            for item in WEARABLE:
                line=data[item]
                factor=wearers if line["scope"].lower().startswith("per wearer") else 1
                wearable+=D(line[band])*factor*D(line.get("defaultQty",1))
            wearable+=sum(D(data[item][band])*count for item,count in counts.items())
            rolls_cost=sum(rolls.values())*D(rates["petgUsdPerRoll"][band])
            shipping=D(rates["shippingUsd"][ship])*[D(.6),D(1),D(1.7)][i]
            base=(wearable*spare+rolls_cost+shipping)*uplift+energy
            lig=D(parts["partsSubtotalCents"])/100*wearers*options[i]*spare*uplift
            audio=D(data["headset"][band])*wearers*spare*uplift
            finish=D(data["finish-kit"][band])*wearers*spare*uplift
            equipment=base+lig+audio
            finished=equipment+finish
            for table,total in (("printColor",base),("equippedPrintColor",equipment),("paintedBase",base+finish),("fullyFinished",finished)):
                assert abs(D(totals[table][band+"Usd"])-total)<D(.0051),(key,table,band)
            current.append((base,lig,audio,finish,finished))
        expected[key]=current
    return expected


def optional_footwear_check(model,catalog):
    option=model["optionalFootwear"]
    source=catalog["optionalFootwear"]
    assert option["trainerIncludedOnce"] is True
    assert D(option["shoePairAndLatchCoupon"]["rawFilamentGrams"])==D("828.94")
    assert D(option["shoePairAndLatchCoupon"]["reservedGrams"])==D("953.28")
    assert option["shoePairAndLatchCoupon"]["wholeRolls"]==1
    assert D(option["shoePairAndLatchCoupon"]["printHours"])==D("138.86")
    assert D(option["shoePairAndLatchCoupon"]["printerEnergyUsd"])==D("2.50")
    assert D(option["splitLastPair"]["reservedGrams"])==D("390.49")
    assert option["splitLastPair"]["wholeRolls"]==1
    assert D(option["splitLastPair"]["printHours"])==D("56.88")
    assert D(option["splitLastPair"]["printerEnergyUsd"])==D("1.02")
    assert option["combinedWithLasts"]["wholeRolls"]==2
    assert D(source["rollPriceUsd"])==D("22.99")
    rows={row["id"]:row for row in catalog["lines"]}
    assert rows["trainers"].get("defaultQty",1)==1
    assert all(rows[item]["defaultQty"]==0 for item in
               ("tpu-footwear-roll","tpu-footwear-energy","tpu-lasts-roll","tpu-lasts-energy"))


def workbook_check(workbook, expected, catalog_prices):
    with ZipFile(workbook) as z:
        assert z.testzip() is None
        root=ET.fromstring(z.read("xl/workbook.xml"))
        assert [x.attrib["name"] for x in root.findall("s:sheets/s:sheet",XML)]==["Summary","Detailed BOM","Assumptions"]
        for file in z.namelist():
            if file.endswith((".xml",".rels")):
                payload=z.read(file)
                assert not re.search(rb"\b[A-Z]:[\\/](?:Users|Desktop)|private[\\/]Workshop[\\/]|mark46-fit\.json",payload),file
        sheet=ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        cells={cell.attrib["r"]:cell for cell in sheet.findall(".//s:c",XML)}
        assert not any(cell.attrib.get("t")=="e" for cell in cells.values())
        def cached(cell):
            return D(cells[cell].findtext("s:v",namespaces=XML))
        assert abs(cached("C12")-D(catalog_prices)/100)<D(.001)
        for i,(key,*_) in enumerate(CASES,6):
            for b,(base,light,audio,finish,total) in enumerate(expected[key]):
                assert abs(cached(chr(67+b)+str(i))-base)<D(.0001)
                assert abs(cached(chr(73+b)+str(i))-total)<D(.0001)
                assert abs(cached(chr(72+b)+str(i+18))-(base+finish))<D(.0001)
                if b==1:
                    for col,value in zip("FGH",(light,audio,finish)):
                        assert abs(cached(col+str(i))-value)<D(.0001)
        for n in (1,2,3):
            sheet=ET.fromstring(z.read(f"xl/worksheets/sheet{n}.xml"))
            assert not any(c.get("t")=="e" for c in sheet.findall(".//s:c",XML))


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--estimates",type=Path,default=ROOT/"build/cost-review/preview-estimates.json")
    p.add_argument("--workbook",type=Path,default=ROOT/"build/cost-review/preview/Mark 43 and 46 Suit Budget.xlsx")
    options=p.parse_args()
    model=json.loads(options.estimates.read_text(encoding="utf8"))
    catalog=json.loads((ROOT/"costs/catalog.json").read_text(encoding="utf8"))
    lighting=json.loads((ROOT/"electronics/tool-free.json").read_text(encoding="utf8"))
    expected=cost_check(model,catalog,lighting)
    optional_footwear_check(model,catalog)
    workbook_check(options.workbook,expected,lighting["partsSubtotalCents"])
    print("Four cases and three price bands reconciled from the saved workbook. No formula errors or fitted input paths.")
