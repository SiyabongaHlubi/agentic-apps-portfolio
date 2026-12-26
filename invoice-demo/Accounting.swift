import Foundation

// Package a fixed set of OOXML parts. Invoice text never becomes a path or command.
func accountingWorkbook(_ request:String)throws -> Data {
 let rows=try JSONDecoder().decode([String:String].self,from:Data(request.utf8))
 guard let summary=rows["summary"],let invoices=rows["invoices"] else{throw billError("Missing accounting sheets.")}
 let fm=FileManager.default
 let dir=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
 try fm.createDirectory(at:dir,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
 defer{try? fm.removeItem(at:dir)}
 let rel="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
 let main="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 let prefix="application/vnd.openxmlformats-officedocument.spreadsheetml"
 func relationships(_ list:[(String,String)])->String{
  let entries=list.enumerated().map{ i,item in
   "<Relationship Id=\"rId\(i+1)\" Type=\"\(rel)/\(item.0)\" Target=\"\(item.1)\"/>"
  }.joined()
  return "<Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\">\(entries)</Relationships>"
 }
 let parts=[
 "[Content_Types].xml":"""
 <Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="xml" ContentType="application/xml"/>
 <Override PartName="/xl/workbook.xml" ContentType="\(prefix).sheet.main+xml"/>
 <Override PartName="/xl/styles.xml" ContentType="\(prefix).styles+xml"/>
 <Override PartName="/xl/worksheets/sheet1.xml" ContentType="\(prefix).worksheet+xml"/>
 <Override PartName="/xl/worksheets/sheet2.xml" ContentType="\(prefix).worksheet+xml"/>
 </Types>
 """,
 "_rels/.rels":relationships([("officeDocument","xl/workbook.xml")]),
 "xl/_rels/workbook.xml.rels":relationships([("worksheet","worksheets/sheet1.xml"),("worksheet","worksheets/sheet2.xml"),("styles","styles.xml")]),
 "xl/workbook.xml":"""
 <workbook xmlns="\(main)" xmlns:r="\(rel)"><sheets>
 <sheet name="Summary" sheetId="1" r:id="rId1"/><sheet name="Invoices" sheetId="2" r:id="rId2"/>
 </sheets><calcPr fullCalcOnLoad="1"/></workbook>
 """,
 "xl/styles.xml":"""
 <styleSheet xmlns="\(main)">
 <numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0.00;[Red](#,##0.00);0.00"/><numFmt numFmtId="165" formatCode="yyyy-mm-dd"/></numFmts>
 <fonts count="2"><font><sz val="11"/><color rgb="FF173349"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>
 <fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF194961"/><bgColor indexed="64"/></patternFill></fill></fills>
 <borders count="1"><border/></borders>
 <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
 <cellXfs count="4"><xf xfId="0" fontId="0" fillId="0" borderId="0" numFmtId="0"/>
 <xf xfId="0" fontId="1" fillId="2" borderId="0" numFmtId="0" applyFill="1" applyFont="1"/>
 <xf xfId="0" numFmtId="164" applyNumberFormat="1"/><xf xfId="0" numFmtId="165" applyNumberFormat="1"/></cellXfs>
 <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>
 """,
 "xl/worksheets/sheet1.xml":summary,"xl/worksheets/sheet2.xml":invoices]
 for (name,xml) in parts {
  let file=dir.appendingPathComponent(name)
  try fm.createDirectory(at:file.deletingLastPathComponent(),withIntermediateDirectories:true)
  try Data(xml.utf8).write(to:file)
 }
 let zip=Process()
 zip.currentDirectoryURL=dir
 zip.executableURL=URL(fileURLWithPath:"/usr/bin/zip")
 zip.arguments=["-q","-X","report.xlsx"]+parts.keys.sorted()
 try zip.run();zip.waitUntilExit()
 guard zip.terminationStatus==0 else{throw billError("Could not package the spreadsheet.")}
 return try Data(contentsOf:dir.appendingPathComponent("report.xlsx"))
}
