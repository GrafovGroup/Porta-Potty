"""Optional lettering tool for the five outlined logos. For normal builds use the supplied SVGs."""
import argparse, io
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.roundingPen import RoundingPen
import uharfbuzz as hb

HOME = Path(__file__).resolve().parent
# Each signature has an original 100-unit symbol and a separate outlined wordmark.
def maple(rev):
    main, cut, light, gold = ('#ffffff','#135525','#A1DDA2','#FFAB27') if rev else ('#11512C','#ffffff','#288757','#EF8300')
    return f"""<path fill="{light}" d="M69 16 88 20v65l-18 5z"/>
<path fill="{main}" d="M16 19h56v70H16zM10 17v-3c0-5 4-8 9-9l42-2 21 4q10 2 10 9v2L69 15zM12 92h64v6H12z"/>
<path fill="{light}" d="m76 92 15-5v6l-15 5z"/>
<path fill="none" stroke="{cut}" stroke-width="4" d="M24 89V31q0-5 5-5h29q5 0 5 5v58"/>
<path fill="{cut}" transform="translate(8 10) scale(.82)" d="m43 37 4 8 4-2-2 12 6-5 1 3 4-1-2 6 2 2-10 8 1 3-7-1v7h-2v-7l-8 1 1-3-10-8 2-2-2-6 5 1 1-3 6 5-2-12 4 2z"/>
<path fill="{gold}" d="M74 19h7v69l-7 2z"/>
<path stroke="{light}" stroke-width="3" stroke-linecap="round" d="M35 32h16"/>"""

def twin(rev):
    first,second=('#fff','#64ECC2') if rev else ('#102F36','#008469')
    return f"""<path fill="{first}" d="M4 93V4h43a26 26 0 0 1 26 26H54a8 8 0 0 0-8-8H23v71z"/>
<path fill="{second}" d="M30 93V36h40a26 26 0 1 1 0 52H55V70h15a8 8 0 0 0 0-16H49v39z"/>
"""

def quick(rev):
    ink,hot=('#fff','#FFB136') if rev else ('#1A2C3A','#EF630C')
    return f"""<g transform="translate(18 0) skewX(-11)">
<path fill="{ink}" fill-rule="evenodd" d="M28 16Q29 9 37 9h40q7 0 8 7l2 7H26zM30 27h53v51H30zm11 8v35h30V35z"/>
<path fill="{hot}" d="M46 40h20v5H46zm0 9h20v5H46zM25 81h64v8H25z"/>
<path fill="{ink}" d="M72 89h12v6H72zm-42 0h12v6H30zM58 60h8v5h-8z"/>
<path fill="{hot}" d="M2 32h23v7H-2zm-7 14h30v7H-9zm15 14h15v7H6z"/>
</g>"""

def coast(rev):
    ink,sun=('#fff','#FFB74A') if rev else ('#104C40','#F39B14')
    return f"""<circle cx="50" cy="50" r="46" stroke-width="6" stroke="{ink}" fill="none"/>
<circle cx="61" cy="30" r="11" fill="{sun}"/>
<path fill="{ink}" d="M12 60 36 23l25 35 12-16 16 21c-16-5-30 2-40-2l-14-21-13 20zM26 62l9-14 9 14z"/>
<path fill="{ink}" d="M16 66c26-9 44 10 69-1l-5 9c-17 7-38-8-58 0zM27 79c15-6 29 5 46 1q-21 17-46-1"/>"""

def clean(rev):
    ink,blue=('#fff','#42E1E1') if rev else ('#143C72','#00A6BF')
    return f"""<path fill="{ink}" d="M50 1C36 20 12 40 12 60a38 38 0 0 0 56 34C38 95 23 66 39 40c5-9 13-18 19-29z"/>
<path fill="{blue}" d="M63 17C55 29 43 39 40 53c-5 23 10 35 27 35 12 0 22-14 21-30-1-12-12-26-25-41z"/>
<path fill="{('#07494B' if rev else '#fff')}" d="M64 33c1 13 5 17 17 19-12 2-16 6-17 19-2-13-5-17-17-19 12-2 15-6 17-19z"/>"""

# slug, symbol, font, axes, spelling, tracking in em, wordmark span, colour pairs
OPTIONS=[
 ('01-maple-door',maple,'inter',dict(wght=830),'Porta-Potty.ca',-.039,391,('#124D2D','#D86A00'),('#fff','#FFAA2C')),
 ('02-double-p',twin,'outfit',dict(wght=770),'porta-potty.ca',-.024,395,('#102F36','#008469'),('#fff','#64ECC2')),
 ('03-express',quick,'barlowcondensed',{},'PORTA-POTTY.CA',.003,396,('#1A2C3A','#E3550B'),('#fff','#FFB136')),
 ('04-coast',coast,'fraunces',dict(wght=790,opsz=75,SOFT=28,WONK=1),'Porta-Potty.ca',-.031,393,('#104C40','#104C40'),('#fff','#fff')),
 ('05-fresh',clean,'nunito',dict(wght=960),'Porta-Potty.ca',-.035,397,('#143C72','#037B95'),('#fff','#42E1E1'))
]

def lettering(path,axes,word,track,span):
    f=TTFont(path)
    if axes:f=instantiateVariableFont(f,axes)
    f.flavor=None
    buf=io.BytesIO()
    f.save(buf)
    font=hb.Font(hb.Face(buf.getvalue()))
    run=hb.Buffer()
    run.add_str(word)
    run.guess_segment_properties()
    hb.shape(font,run)
    glyphs=f.getGlyphSet()
    upm=f['head'].unitsPerEm
    tracking=track*upm
    width=sum(pos.x_advance+tracking for pos in run.glyph_positions)-tracking
    scale=span/width
    # Stroke-free SVG outlines at 10× the viewBox resolution.
    x=0
    paths=['','']
    for info,pos in zip(run.glyph_infos,run.glyph_positions):
        pen=SVGPathPen(glyphs)
        tr=TransformPen(RoundingPen(pen),(scale*10,0,0,-scale*10,(x+pos.x_offset)*scale*10,-pos.y_offset*scale*10))
        glyphs[f.getGlyphName(info.codepoint)].draw(tr)
        paths[info.cluster>=word.index('.')]+=pen.getCommands()
        x+=pos.x_advance+tracking
    baseline=50+f['OS/2'].sCapHeight*scale*.5-(0 if word.isupper() else 3.5)
    return paths,baseline

def main(fonts):
    for slug,icon,family,axes,label,tracking,span,inks,whites in OPTIONS:
        source=next((HOME.parent/'public/static/media').glob('83afe*.woff2')) if family=='inter' else fonts/(family+'.ttf')
        letters,y=lettering(source,axes,label,tracking,span)
        directory=HOME/'options'/slug
        directory.mkdir(parents=True,exist_ok=True)
        svg='<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Porta-Potty.ca" viewBox="0 0 {} 100">\n<title>Porta-Potty.ca</title>\n'
        (directory/'icon.svg').write_text(svg.format(100)+icon(False)+'\n</svg>\n')
        for version,colors in [('ink',inks),('reverse',whites)]:
            draw=svg.format(510)+icon(version=='reverse')+f'\n<g transform="translate({508-span} {y:.2f}) scale(.1)">\n'
            for color,d in zip(colors,letters):draw+=f'<path fill="{color}" d="{d}"/>\n'
            (directory/(version+'.svg')).write_text(draw+'</g>\n</svg>\n')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fonts',type=Path)
    main(parser.parse_args().fonts)
