import UniformTypeIdentifiers
import PDFKit
import Cocoa
import WebKit

let monthly = CommandLine.arguments.contains("--monthly")
// Public demo does not accept external test/data paths.
if CommandLine.arguments.contains("--self-test") || CommandLine.arguments.contains("--restore-test") {
 fputs("Native self-test path mode is disabled in this public demo. Use the isolated Node tests.\n",stderr);exit(2)
}
let test = false
let folder = FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0].appendingPathComponent("Invoice Portfolio Demo")
do {try checkedDirectory(folder,create:true)} catch {fputs("Unsafe demo storage. Refusing to open.\n",stderr);exit(2)}
let file = folder.appendingPathComponent("Invoices.json")
let recovery=Recovery(local:folder,testMode:test)
if CommandLine.arguments.contains("--backup-only") {
 do {try recovery.snapshot();exit(0)} catch {print(error.localizedDescription);exit(1)}
}
if CommandLine.arguments.contains("--backup-status") {
 print(recovery.status());exit(0)
}
let app = NSApplication.shared
func document(_ data:Data?) throws -> PDFDocument {
 guard let data=data, let pdf=PDFDocument(data:data), !pdf.isLocked,
       pdf.allowsCopying, pdf.pageCount>0 else {
  throw NSError(domain:"Invoice",code:1,userInfo:[NSLocalizedDescriptionKey:"Choose a readable, unlocked PDF that permits copying pages."])
 }
 return pdf
}

func combined(_ invoice:Data,_ encoded:String)throws -> Data {
 if encoded.isEmpty {return invoice}
 let result=try document(invoice)
 let bill=try document(Data(base64Encoded:encoded))
 let count=bill.pageCount
 for index in 0..<count {
  guard let page=bill.page(at:index)?.copy() as? PDFPage else {throw CocoaError(.fileReadCorruptFile)}
  result.insert(page,at:result.pageCount)
 }
 guard let bytes=result.dataRepresentation(), PDFDocument(data:bytes)?.pageCount == count+1 else {throw CocoaError(.fileWriteUnknown)}
 return bytes
}
class Controller:NSObject,NSApplicationDelegate,WKScriptMessageHandler,WKNavigationDelegate,NSWindowDelegate {
 func windowShouldClose(_ sender:NSWindow)->Bool {app.terminate(nil);return false}
 func compose(_ fields:[String:String],_ url:URL,_ extra:URL?)throws{
  let draft=["recipient":fields["recipient"] ?? "", "subject":"FICTIONAL DEMO - "+(fields["subject"] ?? ""),
             "body":"Fictional example. No payment is requested.\n\n"+(fields["body"] ?? ""), "invoice":url.lastPathComponent,
             "extra":extra?.lastPathComponent ?? "", "notice":"Fictional portfolio demo. Not sent."]
  let draftURL=url.appendingPathExtension("draft.json")
  try checkedNewFile(draftURL)
  try JSONEncoder().encode(draft).write(to:draftURL,options:.withoutOverwriting)
 }

 var pageVersion = 0
 func renderBill(_ pdf:PDFDocument, _ version:Int, _ index:Int=0) {
  guard version==pageVersion,index<pdf.pageCount else{return}
  let encoded:String=autoreleasepool {
   guard let ref=pdf.page(at:index)?.pageRef else{return ""}
   let crop=ref.getBoxRect(.cropBox)
   let rotated=ref.rotationAngle % 180 != 0
   let size=rotated ? CGSize(width:crop.height,height:crop.width) : crop.size
   guard size.width>0,size.height>0,size.width.isFinite,size.height.isFinite else{return ""}
   let scale=min(1500/size.width,2200/size.height)
   guard scale.isFinite else{return ""}
   let w=Int(ceil(size.width*scale)), h=Int(ceil(size.height*scale))
   guard let ctx=CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:0,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue) else{return ""}
   ctx.setFillColor(gray:1,alpha:1)
   ctx.fill(CGRect(x:0,y:0,width:w,height:h))
   ctx.scaleBy(x:scale,y:scale)
   ctx.concatenate(ref.getDrawingTransform(.cropBox,rect:CGRect(origin:.zero,size:size),rotate:0,preserveAspectRatio:true))
   ctx.drawPDFPage(ref)
   guard let image=ctx.makeImage() else{return ""}
   return NSBitmapImageRep(cgImage:image).representation(using:.png,properties:[:])?.base64EncodedString() ?? ""
  }
  web.evaluateJavaScript("billPage(\(version),\(index),\(pdf.pageCount),'\(encoded)')"){_,_ in
   if !encoded.isEmpty {self.renderBill(pdf,version,index+1)}
  }
 }
 func showPreview(_ data:Data,_ bill:String)throws {
  var separate=false
  if !bill.isEmpty {
   guard let bytes=Data(base64Encoded:bill),let attachment=PDFDocument(data:bytes) else {throw billError("Cannot preview the electricity bill.")}
   separate=attachment.isLocked || !attachment.allowsCopying
  }
  let bytes=try combined(data,separate ? "" : bill)
  let pdf=try document(bytes)
  if test {try bytes.write(to:folder.appendingPathComponent("preview.pdf"));exit(0)}
  let size=window.screen?.visibleFrame.size ?? window.frame.size
  let view=PDFView(frame:NSMakeRect(0,0,min(820,size.width*0.75),min(900,size.height*0.68)))
  view.displayMode = .singlePageContinuous
  view.document=pdf
  view.autoScales=true
  let alert=NSAlert()
  alert.messageText="Invoice preview · \(pdf.pageCount) " + (pdf.pageCount==1 ? "page":"pages")
  if separate {alert.informativeText="The electricity bill is a separate PDF. Use Preview bill in the editor to view it."}
  alert.accessoryView=view
  alert.addButton(withTitle:"Done")
  alert.beginSheetModal(for:window)
 }
 let backupQueue=DispatchQueue(label:"org.example.invoiceportfolio.demo.backup",qos:.utility)
 var candidate:Data?
 var loadedData:Data?
 func updateBackup(_ mode:String="status") {
  backupQueue.async {
   var state=[String:String]()
   do {
    if mode=="pause" || mode=="resume" {try recovery.setPaused(mode=="pause")}
    if ["manual","automatic","resume"].contains(mode){try recovery.snapshot(manual:mode=="manual")}
    state=recovery.status()
   } catch {state=recovery.status();state["error"]=error.localizedDescription}
   if let encoded=try? JSONEncoder().encode(state).base64EncodedString(){
    DispatchQueue.main.async {self.run("backupState('\(encoded)')")}
   }
  }
 }
 func attachPDF(_ bytes:Data,name:String)throws {
 guard bytes.count<=25*1024*1024 else {throw billError("Choose a PDF smaller than 25 MB.")}
 let bill=try prepareBill(bytes)
 if bill.mode != "original" {
 let alert=NSAlert()
 alert.messageText=bill.mode=="printed" ? "Append a printed copy?" : "Attach the original as a separate PDF?"
 alert.informativeText=bill.mode=="printed" ? "The bill allows printing but restricts copying. Check the printed pages in Preview bill before saving." : "This bill is locked or restricts printing and copying. Exports and local drafts will include two files. Anyone opening a locked bill needs its password."
 alert.addButton(withTitle:"Continue")
 alert.addButton(withTitle:"Cancel")
 guard alert.runModal() == .alertFirstButtonReturn else {return}
 }
 let payload=try JSONSerialization.data(withJSONObject:["name":name,"pages":bill.pages,"mode":bill.mode,"data":bill.data.base64EncodedString()])
 self.run("setBill('\(payload.base64EncodedString())')")
 let source=PDFDocument(data:bytes)
 let text=(source?.isLocked==false ? source?.string : nil) ?? ""
 let pattern="(?im)(?:total\\s+(?:amount\\s+)?due|amount\\s+payable|total\\s+payable)\\s*[:R\\s]*([0-9][0-9, ]*\\.[0-9]{2})"
 let re=try NSRegularExpression(pattern:pattern)
 let ns=text as NSString
 let amounts=Set(re.matches(in:text,range:NSRange(location:0,length:ns.length)).compactMap { hit -> String? in
  let v=ns.substring(with:hit.range(at:1)).replacingOccurrences(of:",",with:"").replacingOccurrences(of:" ",with:"")
  guard let number=Double(v),number.isFinite,number>=0,number<=99999999 else{return nil};return String(format:"%.2f",number)
 })
 let suggestion=try JSONSerialization.data(withJSONObject:["amount":amounts.count==1 ? amounts.first! : ""])
 run("suggestBill('\(suggestion.base64EncodedString())')")
 }
 func loadCandidate(_ url:URL)throws{
  try checkedFile(url)
  let bytes=try Data(contentsOf:url)
  try validateArchive(bytes)
  candidate=bytes
  run("restore('\(bytes.base64EncodedString())')")
 }
 var mailRound=0
 var mailing=false
 var batch:URL?
 var window:NSWindow!
 var web:WKWebView!
 func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
 func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply {
 if batch != nil {return .terminateCancel}
 if window.isDocumentEdited && !test {
 let a=NSAlert();a.messageText="Discard unsaved invoice changes?";a.addButton(withTitle:"Keep editing");a.addButton(withTitle:"Discard")
 if a.runModal() == .alertFirstButtonReturn {return .terminateCancel}
 }
 return .terminateNow
 }
 func applicationDidFinishLaunching(_ note:Notification){
 let menu=NSMenu()
 for (name,items) in [("Invoices",[("Quit","terminate:","q")]),("Edit",[("Undo","undo:","z"),("Cut","cut:","x"),("Copy","copy:","c"),("Paste","paste:","v"),("Select All","selectAll:","a")])] {
 let sub=NSMenu(title:name);menu.addItem(withTitle:name,action:nil,keyEquivalent:"").submenu=sub
 for (label,action,key) in items {sub.addItem(withTitle:label,action:NSSelectorFromString(action),keyEquivalent:key)}
 }
 app.mainMenu=menu
 let config=WKWebViewConfiguration()
 config.websiteDataStore = .nonPersistent()
 config.userContentController.add(self,name:"native")
 web=WKWebView(frame:.zero,configuration:config);web.navigationDelegate=self
 window=NSWindow(contentRect:NSMakeRect(0,0,1240,810),styleMask:[.titled,.closable,.resizable,.miniaturizable],backing:.buffered,defer:false)
 window.delegate=self;window.isReleasedWhenClosed=false;window.title="Invoice Portfolio Demo";window.minSize=NSSize(width:880,height:600);window.contentView=web;window.center()
 if test {window.orderBack(nil)}
 if !test && !monthly {window.makeKeyAndOrderFront(nil);app.activate(ignoringOtherApps:true)}
 let u=Bundle.main.url(forResource:"index",withExtension:"html")!
 web.loadFileURL(u,allowingReadAccessTo:u)
 }
 func run(_ code:String){web.evaluateJavaScript(code){_,err in if let e=err {NSLog("%@",e.localizedDescription);if test {exit(3)}}}}
 func webView(_ view:WKWebView,decidePolicyFor navigationAction:WKNavigationAction,decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
  let allowed=Bundle.main.url(forResource:"index",withExtension:"html")
  decisionHandler(navigationAction.request.url == allowed ? .allow : .cancel)
 }
 func webView(_ view:WKWebView,didFinish navigation:WKNavigation!){
 do{
 try checkedDirectory(folder)
 loadedData=try checkedFile(file,allowMissing:true) ? Data(contentsOf:file) : nil
 let content=loadedData?.base64EncodedString() ?? ""
 if test && CommandLine.arguments.contains("--restore-test"){
  run("window.recoveryTest=true;start('\(content)',false)")
  try loadCandidate(folder.appendingPathComponent("Candidate.json"))
  return
 }
 let dark=UserDefaults.standard.string(forKey:"appearance") != "light"
 run("setAppearance(\(dark));window.monthly=\(monthly);start('\(content)',\(test && !monthly))")
 }catch{failure(error)}
 }
 func failure(_ error:Error){if test || monthly {exit(4)};NSAlert(error:error).runModal();batch=nil;run("busy=false;document.body.inert=false;if(exporting)endBatch(false)")}
 func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage){
 guard let msg=message.body as? [String:String],let action=msg["action"] else{return}
 let value=msg["value"] ?? ""
 do{
 switch action{
 case "attach":
 let panel=NSOpenPanel()
 panel.allowedContentTypes=[.pdf]
 panel.prompt="Attach bill"
 panel.message="Choose the electricity PDF to append to this invoice."
 window.makeKeyAndOrderFront(nil)
 panel.beginSheetModal(for:window) { response in
 guard response == .OK, let url=panel.url else {return}
 do {
 try checkedFile(url)
 try self.attachPDF(Data(contentsOf:url),name:url.lastPathComponent)
 } catch {self.failure(error)}
 }
 case "reminder":
 let draft=["recipient":msg["recipient"] ?? "", "subject":"FICTIONAL DEMO - "+(msg["subject"] ?? ""),
            "body":"Fictional example. No payment is requested.\n\n"+(msg["body"] ?? ""), "notice":"Fictional portfolio demo. Not sent."]
 let drafts=folder.appendingPathComponent("Drafts")
 try checkedDirectory(drafts,create:true)
 let draftURL=drafts.appendingPathComponent(UUID().uuidString+".json")
 try checkedNewFile(draftURL)
 try JSONEncoder().encode(draft).write(to:draftURL,options:.withoutOverwriting)
 run("notice('Local reminder draft saved. No email was sent.')")
 case "receipt":
 let fields=try JSONDecoder().decode([String:String].self,from:Data(value.utf8))
 let panel=NSSavePanel();panel.allowedContentTypes=[.pdf];panel.nameFieldStringValue="FICTIONAL DEMO - Receipt "+(fields["invoice"] ?? "")+".pdf"
 guard panel.runModal() == .OK,let url=panel.url else{return}
 let receipt=try receiptPDF(fields)
 try checkedNewFile(url)
 try receipt.write(to:url,options:.withoutOverwriting);run("notice('Receipt PDF saved')")
 case "attachDrop":
 guard let bytes=Data(base64Encoded:value) else{throw billError("Invalid dropped PDF.")}
 try attachPDF(bytes,name:URL(fileURLWithPath:msg["name"] ?? "Electricity.pdf").lastPathComponent)
 case "saveCSV":
 let panel=NSSavePanel();panel.nameFieldStringValue="FICTIONAL DEMO - "+URL(fileURLWithPath:msg["name"] ?? "Report.csv").lastPathComponent;panel.allowedContentTypes=[.commaSeparatedText]
 guard panel.runModal() == .OK,let url=panel.url else{return}
 try checkedNewFile(url)
 try Data(value.utf8).write(to:url,options:.withoutOverwriting);run("notice('Fictional demo CSV saved')")
 case "bankCSV":
 let panel=NSOpenPanel();panel.allowedContentTypes=[.commaSeparatedText]
 guard panel.runModal() == .OK,let url=panel.url else{return}
 try checkedFile(url)
 let bytes=try Data(contentsOf:url);guard bytes.count<=5*1024*1024,String(data:bytes,encoding:.utf8) != nil else{throw billError("Select a UTF-8 CSV under 5 MB.")}
 run("bankCSV('\(bytes.base64EncodedString())')")
 case "billPages":
 guard let version=Int(msg["version"] ?? "") else{return}
 pageVersion=version
 if let bytes=Data(base64Encoded:value),let pdf=PDFDocument(data:bytes), !pdf.isLocked,pdf.pageCount>0 {
  renderBill(pdf,version)
 }else{run("billPage(\(version),0,0,'')")}
 case "previewBill":
 let view=PDFView(frame:NSMakeRect(0,0,470,520))
 guard let bytes=Data(base64Encoded:value),let pdf=PDFDocument(data:bytes) else {throw billError("Cannot preview the bill.")};view.document=pdf
 view.autoScales=true
 let alert=NSAlert()
 alert.messageText="Electricity bill"
 alert.accessoryView=view
 alert.addButton(withTitle:"Done")
 alert.runModal()
 case "complete":if monthly {exit(0)}
 case "appearance":if value=="dark" || value=="light" {UserDefaults.standard.set(value,forKey:"appearance")}
 case "dirty":window.isDocumentEdited=value=="yes"
 case "ensureBackup":updateBackup("automatic")
 case "backupStatus":updateBackup()
 case "cloudNow":updateBackup("manual")
 case "pauseBackup":updateBackup("pause")
 case "resumeBackup":updateBackup("resume")
 case "showBackups":
 guard try checkedDirectory(recovery.cloud,allowMissing:true) else{throw billError("No backup folder yet. Choose Back up now to create local demo backups.")}
 NSWorkspace.shared.open(recovery.cloud)
 case "discardCandidate":candidate=nil
 case "save","applyRestore":
 let lock=folder.appendingPathComponent("Database.lock")
 let fd=try checkedLock(lock)
 defer{close(fd)}
 guard flock(fd,LOCK_EX)==0 else{throw billError("Could not lock invoice database.")}
 let existing=try checkedFile(file,allowMissing:true) ? Data(contentsOf:file) : nil
 guard existing==loadedData else{throw billError("Invoices changed in another instance. Quit and reopen before saving.")}
 let bytes:Data
 if action=="applyRestore" {
  guard let original=candidate else{throw billError("Select the backup again.")}
  bytes=original
  if let existing=existing {try recovery.safetyCopy(existing)}
  candidate=nil
 } else {bytes=Data(value.utf8)}
 try validateArchive(bytes)
 let previous=folder.appendingPathComponent("Previous.json")
 try checkedFile(previous,allowMissing:true)
 if let existing=existing {try existing.write(to:previous,options:.atomic)}
 try checkedFile(file,allowMissing:true)
 try bytes.write(to:file,options:.atomic)
 loadedData=bytes
 if !test && !monthly {updateBackup("automatic")}
 if monthly {try? recovery.snapshot()}
 run("saved()")
 case "accounting":
 let target:URL
 if test {target=folder.appendingPathComponent("accounts.xlsx")}
 else {
  let panel=NSSavePanel()
  panel.nameFieldStringValue="Demo accounts "+(msg["range"] ?? "")+".xlsx"
  if let format=UTType(filenameExtension:"xlsx"){panel.allowedContentTypes=[format]}
  guard panel.runModal() == .OK,let selected=panel.url else{return}
  target=selected
 }
 try checkedNewFile(target)
 try accountingWorkbook(value).write(to:target,options:.withoutOverwriting)
 run("el('ledger').close();notice('Workbook saved')")
 case "backup":
 let panel=NSSavePanel();panel.nameFieldStringValue="FICTIONAL DEMO - Invoice backup.json"
 if panel.runModal() == .OK,let url=panel.url {try checkedFile(file);try checkedNewFile(url);try Data(contentsOf:file).write(to:url,options:.withoutOverwriting);run("notice('Fictional demo backup saved')")}
 case "restore":
 let panel=NSOpenPanel();panel.allowedContentTypes=[.json]
 if try checkedDirectory(recovery.cloud,allowMissing:true){panel.directoryURL=recovery.cloud}
 if panel.runModal() == .OK,let url=panel.url {try loadCandidate(url)}
 case "mail":
 mailing=true;mailRound+=1
 let dir=folder.appendingPathComponent("Drafts-"+UUID().uuidString)
 try checkedDirectory(dir,create:true)
 batch=dir;run("stepPDF()")
 case "batch":
 mailing=false
 var root=folder
 if !test {
 let panel=NSOpenPanel();panel.canChooseDirectories=true;panel.canChooseFiles=false;panel.canCreateDirectories=true;panel.prompt="Export here"
 guard panel.runModal() == .OK,let chosen=panel.url else {run("endBatch(false)");return}
 root=chosen
 }
 let name="Rental Invoices "+String(value.filter{$0.isNumber || $0=="-"})
 var dest=root.appendingPathComponent(name)
 var i=1
 try checkedDirectory(root)
 while try checkedDirectory(dest,allowMissing:true){i+=1;dest=root.appendingPathComponent(name+" (\(i))")}
 try checkedDirectory(dest,create:true)
 batch=dest;run("stepPDF()")
 case "finish":
 if test {
 if !mailing {run("testMail(1)");return}
 if mailRound==1 {run("testMail(2)");return}
 exit(0)
 }
 if let dir=batch {try checkedDirectory(dir);NSWorkspace.shared.open(dir)}
 batch=nil;run("endBatch(true)")
 case "originalPDF":
 guard let bytes=Data(base64Encoded:value),PDFDocument(data:bytes) != nil else{throw billError("No archived invoice PDF.")}
 let panel=NSSavePanel();panel.allowedContentTypes=[.pdf];panel.nameFieldStringValue=(msg["name"] ?? "Original")+" - original.pdf"
 guard panel.runModal() == .OK,let url=panel.url else{return}
 try checkedNewFile(url)
 try bytes.write(to:url,options:.withoutOverwriting);run("notice('Original invoice saved')")
 case "part","print","fullPreview","archiveIssue":
 var destination:URL?
 if action=="fullPreview" || action=="archiveIssue" {destination=nil}
 else if action=="part",let dir=batch {
 let name=String(value.filter{$0.isLetter || $0.isNumber || $0=="-" || $0=="_"})
 let url=dir.appendingPathComponent(name+".pdf")
 destination=url
 if FileManager.default.fileExists(atPath:url.path){throw CocoaError(.fileWriteFileExists)}
 }
 else if test {destination=folder.appendingPathComponent("sample.pdf")}
 else {
 let panel=NSSavePanel();panel.allowedContentTypes=[.pdf];panel.nameFieldStringValue=value+".pdf"
 guard panel.runModal() == .OK,let chosen=panel.url else{return}
 destination=chosen
 }
 let target=destination
 web.evaluateJavaScript("window.pdfScroll=window.scrollY;document.body.classList.add('exporting');window.scrollTo(0,0);document.querySelector('article').offsetHeight"){height,_ in
 let config=WKPDFConfiguration()
 config.rect=CGRect(x:0,y:0,width:794,height:max(1123,height as? Int ?? 1123))
 self.web.createPDF(configuration:config){result in
 self.run("document.body.classList.remove('exporting');window.scrollTo(0,window.pdfScroll)")
 do {
 let data=try result.get()
 guard let pdf=CGPDFDocument(CGDataProvider(data:data as CFData)!),let page=pdf.page(at:1) else {throw CocoaError(.fileReadCorruptFile)}
 var box=CGRect(x:0,y:0,width:595.28,height:841.89)
 let out=NSMutableData()
 guard let consumer=CGDataConsumer(data:out),let ctx=CGContext(consumer:consumer,mediaBox:&box,nil) else {throw CocoaError(.fileWriteUnknown)}
 ctx.beginPDFPage(nil);ctx.concatenate(page.getDrawingTransform(.mediaBox,rect:box,rotate:0,preserveAspectRatio:true));ctx.drawPDFPage(page);ctx.endPDFPage();ctx.closePDF()
 if action=="archiveIssue" {
  let attachment=msg["bill"] ?? ""
  let bill=Data(base64Encoded:attachment).flatMap{PDFDocument(data:$0)}
  let separate=bill.map{$0.isLocked || !$0.allowsCopying} ?? false
  let archived=try combined(out as Data,separate ? "" : attachment)
  self.run("captureIssued('\(archived.base64EncodedString())')");return
 }
 guard let url=target else {try self.showPreview(out as Data,msg["bill"] ?? "");return}
 let extra=try exportInvoice(out as Data,msg["bill"] ?? "",to:url)
 if action=="part" {if self.mailing {try self.compose(msg,url,extra)};self.run("stepPDF()");return}
 self.run(extra == nil ? "notice('PDF saved')" : "notice('Invoice and separate electricity PDF saved')")
 if test {exit(0)}
 } catch {self.failure(error)}
 }
 }
 case "pass":if test {exit(0)}
 case "fail":if test {exit(2)}
 default:break
 }
 }catch{failure(error)}
 }
}
let controller=Controller()
app.delegate=controller
app.setActivationPolicy((test || monthly) ? .prohibited : .regular)
app.run()
