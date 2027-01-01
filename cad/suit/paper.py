"""Small US Letter layout library for the local workshop packets.

All drawing coordinates use mm from top left. Font sizes are explicitly in pt.
"""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
import numpy as np

INK="#242727"
RED="#A42D1B"
SOFT="#67615A"
RULE="#C8C2B9"
MIST="#F4F1EA"
PINK="#F8E6DF"
COOL="#246479"
GOLD="#94602B"
WHITE="#FFFFFF"
W,H = [v/mm for v in letter]


def register():
    folder=Path("C:/Windows/Fonts")
    choices=[("segoeui","segoeuib","georgia"),("arial","arialbd","times")]
    for files in choices:
        paths=[folder/(name+".ttf") for name in files]
        if all(f.is_file() for f in paths):
            for face,file in zip(("Book","Bold","Title"),paths):
                if face not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(face,str(file)))
            return "Book","Bold","Title"
    return "Helvetica","Helvetica-Bold","Times-Roman"


BOOK,BOLD,TITLE=register()


def measure(text,size=10,font=BOOK):
    return pdfmetrics.stringWidth(str(text),font,size)/mm


def wrap(text,width,size,font):
    lines=[]
    for para in str(text).split("\n"):
        row=""
        for word in para.split(" "):
            line=(row+" "+word).strip()
            if row and measure(line,size,font)>width:
                lines.append(row)
                row=word
            else:row=line
        lines.append(row)
    return lines


class Book:
    def __init__(self,path,title,section,footer="LOCAL FITTING   /   NO PUBLIC SHARING   /   DIMENSIONS IN MM"):
        self.footer=footer
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.c=canvas.Canvas(str(path),pagesize=letter,pageCompression=1)
        self.c.setAuthor("Suit Workshop")
        self.c.setTitle(title)
        self.c.setCreator("Workshop engineering packet")
        self.section=section
        self.page=0
        self.width=W
        self.height=H

    def start(self,tag,title,subtitle=None,*,scale=False,bookmark=None):
        if self.page:self.c.showPage()
        self.page+=1
        self.c.setLineCap(1)
        self.c.setLineJoin(1)
        if bookmark is not False:
            anchor=f"p{self.page:03d}"
            self.c.bookmarkPage(anchor)
            self.c.addOutlineEntry(bookmark or title,anchor,level=0)
        self.txt(13,14,self.section.upper(),8.7,BOLD,RED)
        self.txt(W-13,14,tag.upper(),8.7,BOLD,SOFT,"right",maxw=103)
        self.line(13,18,W-13,18,.26,RULE)
        self.txt(12.5,29,title,24,TITLE,INK,maxw=W-25)
        if subtitle:self.para(13,36,subtitle,W-26,10,4.6,SOFT)
        if scale:
            self.ruler(13,263)
        else:
            self.line(13,261,W-13,261,.25,RULE)
            self.txt(13,267,self.footer,8.2,BOLD,SOFT)
        self.txt(W-13,267,f"{self.page:02d}",11,BOLD,INK,"right")
        return self.page

    def txt(self,x,y,value,size=10,font=BOOK,color=INK,align="left",maxw=None):
        value=str(value)
        if maxw and measure(value,size,font)>maxw:
            size*=maxw/measure(value,size,font)
        if size<7.15:raise ValueError(f"Text needs a wider column on page {self.page} ({size:.1f} pt): {value}")
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font,size)
        method={"left":self.c.drawString,"right":self.c.drawRightString,"center":self.c.drawCentredString}[align]
        method(x*mm,(H-y)*mm,value)

    def para(self,x,y,text,width,size=10,step=4.7,color=INK,font=BOOK):
        for line in wrap(text,width,size,font):
            self.txt(x,y,line,size,font,color,maxw=width)
            y+=step
        return y

    def line(self,x1,y1,x2,y2,t=.25,color=RULE,dash=False):
        self.c.setLineWidth(t*mm)
        self.c.setStrokeColor(HexColor(color))
        if dash:self.c.setDash([2.1*mm,1.3*mm])
        self.c.line(x1*mm,(H-y1)*mm,x2*mm,(H-y2)*mm)
        if dash:self.c.setDash([])

    def rect(self,x,y,w,h,fill=None,edge=None,t=.25):
        if fill:self.c.setFillColor(HexColor(fill))
        if edge:self.c.setStrokeColor(HexColor(edge))
        self.c.setLineWidth(t*mm)
        self.c.rect(x*mm,(H-y-h)*mm,w*mm,h*mm,stroke=bool(edge),fill=bool(fill))

    def circle(self,x,y,r,edge=INK,fill=None,t=.23):
        if fill:self.c.setFillColor(HexColor(fill))
        if edge:self.c.setStrokeColor(HexColor(edge))
        self.c.setLineWidth(t*mm)
        self.c.circle(x*mm,(H-y)*mm,r*mm,stroke=bool(edge),fill=bool(fill))

    def cross(self,x,y,color=RED,size=2.,t=.22):
        self.line(x-size,y,x+size,y,t,color)
        self.line(x,y-size,x,y+size,t,color)

    def poly(self,vertices,color=INK,t=.25,close=False,fill=None,dash=False):
        pts=np.asarray(vertices)
        if len(pts)<2:return
        path=self.c.beginPath()
        path.moveTo(pts[0,0]*mm,(H-pts[0,1])*mm)
        for x,y in pts[1:]:
            path.lineTo(x*mm,(H-y)*mm)
        if close:path.close()
        self.c.setLineWidth(t*mm)
        if color:self.c.setStrokeColor(HexColor(color))
        if fill:self.c.setFillColor(HexColor(fill))
        if dash:self.c.setDash([2*mm,1*mm])
        self.c.drawPath(path,stroke=bool(color),fill=bool(fill))
        if dash:self.c.setDash([])

    def begin_clip(self,x,y,w,h):
        self.c.saveState()
        path=self.c.beginPath()
        path.rect(x*mm,(H-y-h)*mm,w*mm,h*mm)
        self.c.clipPath(path, stroke=0, fill=0)

    def end_clip(self):
        self.c.restoreState()

    def image(self,img,x,y,w,h):
        obj=ImageReader(img)
        self.c.drawImage(obj,x*mm,(H-y-h)*mm,w*mm,h*mm,preserveAspectRatio=True,anchor="c",mask="auto")

    def ruler(self,x,y):
        self.line(x,y,x+100,y,.26,INK)
        for i in range(101):
            h=3 if not i%10 else 2 if not i%5 else .85
            self.line(x+i,y,x+i,y-h,.16,INK)
        self.txt(x,y+4,"0",8.2,BOLD,INK)
        self.txt(x+100,y+4,"100 mm",8.2,BOLD,INK,"right")
        self.txt(x+106,y+1,"Actual size   /   100%   /   Local only",8.5,BOLD,RED)

    def note(self,y,title,text,h=25):
        self.rect(13,y,W-26,h,MIST)
        self.rect(13,y,1.1,h,RED)
        self.txt(18,y+6.8,title,10.6,BOLD,RED)
        end=self.para(18,y+12.6,text,W-36,9.5,4.5,INK)
        if end>y+h+2:
            raise ValueError(f"Note overrun on page {self.page}: {title}")
        return y+h

    def check(self,x,y,label,w=172):
        self.rect(x,y-3.1,3.5,3.5,None,SOFT)
        self.txt(x+6,y,label,9.6,BOOK,INK,maxw=w-6)

    def save(self):
        self.c.save()
        print(f"Wrote {self.path.name}, {self.page} pages")
