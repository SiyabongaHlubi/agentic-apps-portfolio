import PDFKit
import Cocoa

func billError(_ message:String)->NSError {
 NSError(domain:"Invoice",code:1,userInfo:[NSLocalizedDescriptionKey:message])
}

func prepareBill(_ bytes:Data)throws -> (data:Data,pages:Int,mode:String) {
 guard let pdf=PDFDocument(data:bytes) else {throw billError("This file isn’t a readable PDF. Download a fresh copy of the bill.")}
 if pdf.isLocked {return (bytes,0,"locked")}
 guard pdf.pageCount>0 else {throw billError("This PDF has no pages.")}
 if pdf.allowsCopying {return (bytes,pdf.pageCount,"original")}
 if !pdf.allowsPrinting {return (bytes,pdf.pageCount,"separate")}

 // Render the visible crop of printable bills, keeping the original page size.
 let output=NSMutableData()
 let error=billError("Couldn’t print the bill. Please use a different PDF.")
 guard let consumer=CGDataConsumer(data:output),let ctx=CGContext(consumer:consumer,mediaBox:nil,nil) else {throw error}
 for i in 0..<pdf.pageCount {
  try autoreleasepool {
   guard let page=pdf.page(at:i),let ref=page.pageRef else {throw error}
   let crop=ref.getBoxRect(.cropBox)
   let sideways=ref.rotationAngle % 180 != 0
   var box=CGRect(origin:.zero,size:sideways ? CGSize(width:crop.height,height:crop.width) : crop.size)
   let longest=max(box.width,box.height)
   guard longest.isFinite, longest>0, longest<20000 else {throw error}
   let scale=min(2,3600/longest)
   let pixels=CGRect(x:0,y:0,width:ceil(box.width*scale),height:ceil(box.height*scale))
   guard let raster=CGContext(data:nil,width:Int(pixels.width),height:Int(pixels.height),bitsPerComponent:8,bytesPerRow:0,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue) else {throw error}
   raster.setFillColor(gray:1,alpha:1)
   raster.fill(pixels)
   // Fit in page points first. The PDF transform may cap enlargement at 1x.
   raster.scaleBy(x:pixels.width/box.width,y:pixels.height/box.height)
   raster.concatenate(ref.getDrawingTransform(.cropBox,rect:box,rotate:0,preserveAspectRatio:true))
   raster.drawPDFPage(ref)
   guard let image=raster.makeImage() else {throw error}
   ctx.beginPage(mediaBox:&box)
   ctx.draw(image,in:box)
   ctx.endPage()
  }
 }
 ctx.closePDF()
 guard PDFDocument(data:output as Data)?.pageCount==pdf.pageCount else {throw error}
 return (output as Data,pdf.pageCount,"printed")
}

func exportInvoice(_ data:Data,_ encoded:String,to url:URL)throws -> URL? {
 try checkedNewFile(url)
 if !encoded.isEmpty {
  guard let bytes=Data(base64Encoded:encoded),let pdf=PDFDocument(data:bytes) else {throw billError("Please reattach the electricity PDF.")}
  if pdf.isLocked || !pdf.allowsCopying {
   let base=url.deletingPathExtension().path+" - Electricity"
   var extra=URL(fileURLWithPath:base+".pdf")
   var n=1
   while try checkedFile(extra,allowMissing:true) {
    n+=1
    extra=URL(fileURLWithPath:base+" (\(n)).pdf")
   }
   try bytes.write(to:extra,options:.withoutOverwriting)
   do {try data.write(to:url,options:.withoutOverwriting)}
   catch {try? FileManager.default.removeItem(at:extra);throw error}
   return extra
  }
 }
 try combined(data,encoded).write(to:url,options:.withoutOverwriting)
 return nil
}

// A receipt is a record of an explicitly entered payment, not a tax invoice.
func receiptPDF(_ f:[String:String])throws -> Data {
 let output=NSMutableData()
 var box=CGRect(x:0,y:0,width:595.28,height:841.89)
 guard let consumer=CGDataConsumer(data:output),let ctx=CGContext(consumer:consumer,mediaBox:&box,nil) else{throw billError("Could not create receipt.")}
 ctx.beginPDFPage(nil)
 NSGraphicsContext.saveGraphicsState()
 NSGraphicsContext.current=NSGraphicsContext(cgContext:ctx,flipped:false)
 let ink=NSColor(calibratedRed:0.09,green:0.20,blue:0.29,alpha:1),accent=NSColor(calibratedRed:0.04,green:0.45,blue:0.39,alpha:1)
 func draw(_ value:String,_ y:CGFloat,_ size:CGFloat=13,_ bold:Bool=false,_ color:NSColor = .black){
  let font=bold ? NSFont.boldSystemFont(ofSize:size):NSFont.systemFont(ofSize:size)
  (value as NSString).draw(in:CGRect(x:48,y:y,width:499,height:56),withAttributes:[.font:font,.foregroundColor:color])
 }
 ctx.setFillColor(accent.cgColor);ctx.fill(CGRect(x:48,y:778,width:499,height:5))
 draw(f["trust"] ?? "",710,23,true,ink);draw("PAYMENT RECEIPT",675,18,true,accent)
 draw("FICTIONAL DEMO — NOT A REAL PAYMENT RECEIPT",650,12,true,.systemRed)
 draw(f["amount"] ?? "",600,32,true,accent)
 let entries=[("Invoice",f["invoice"]),("Tenant",f["tenant"]),("Property",f["property"]),("Payment date",f["date"]),("Method",f["method"]),("Reference",f["reference"]),("Receipt ID",f["receiptId"])]
 for (i,pair) in entries.enumerated(){draw(pair.0+": "+(pair.1 ?? ""),545-CGFloat(i)*59,13,false,ink)}
 draw("Fictional payment example only. No real payment is acknowledged.",100,12,false,ink)
 NSGraphicsContext.restoreGraphicsState();ctx.endPDFPage();ctx.closePDF()
 guard PDFDocument(data:output as Data)?.pageCount==1 else{throw billError("Could not verify receipt PDF.")}
 return output as Data
}
