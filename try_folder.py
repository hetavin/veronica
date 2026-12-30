"""For "window.py --try" and the tests: a folder with two files to try. "Documents" and the others are folders in it then, never the real ones"""
import zipfile
import safety


def sheet(path):
    """A small real Excel file"""
    head, ns = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', "http://schemas.openxmlformats.org/"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", f'{head}<Types xmlns="{ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr("_rels/.rels", f'{head}<Relationships xmlns="{ns}package/2006/relationships"><Relationship Id="r1" Type="{ns}officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", f'{head}<workbook xmlns="{ns}spreadsheetml/2006/main" xmlns:r="{ns}officeDocument/2006/relationships"><sheets><sheet name="Test" sheetId="1" r:id="r1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", f'{head}<Relationships xmlns="{ns}package/2006/relationships"><Relationship Id="r1" Type="{ns}officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f'{head}<worksheet xmlns="{ns}spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"><v>2026</v></c></row></sheetData></worksheet>')


def make(box):
    """"Documents" and the other main folders are folders in the box now"""
    for f in safety.MAIN:
        (box / f).mkdir(parents=True, exist_ok=True)
        safety.MAIN[f] = box / f
    if not (box / "made").exists():                         # only once: the user may delete them
        sheet(box / "Documents/budget 2026.xlsx")
        (box / "Downloads/setup.exe").write_text("this is no program")
        (box / "made").write_text("")
