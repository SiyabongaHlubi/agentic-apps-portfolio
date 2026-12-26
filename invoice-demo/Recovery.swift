import Foundation
import PDFKit
import CryptoKit

typealias Record = [String:Any]
func validateArchive(_ data:Data)throws {
 let bad=billError("Invalid invoice backup. Check the version, invoice records and properties.")
 guard let db=try JSONSerialization.jsonObject(with:data) as? Record,db["version"] as? Int == 2,
       let properties=db["properties"] as? [Record],!properties.isEmpty,let items=db["items"] as? [Record] else {throw bad}
 if let raw=db["audit"] {
  guard let audit=raw as? [Record],audit.allSatisfy({e in ["timestamp","collection","record","action","fields"].allSatisfy{e[$0] is String}}) else{throw bad}
 }
 let ids=Set(properties.compactMap{$0["prefix"] as? String})
 if let raw=db["expenses"] {
  guard let expenses=raw as? [Record] else{throw bad}
  var seenExpenses=Set<String>()
  for e in expenses {
   guard let id=e["id"] as? String,!id.isEmpty,seenExpenses.insert(id).inserted,let prefix=e["prefix"] as? String,ids.contains(prefix),let amount=e["amount"] as? Int,amount>0,amount<=9_999_999_900,
    e["date"] is String,e["category"] is String,e["description"] is String,e["recorded"] is String else{throw bad}
  }
 }
 guard ids.count==properties.count,!ids.contains("") else{throw bad}
 var seen=Set<String>()
 for x in properties+items {
  for k in "month issued due rent power tenant ref street town prefix trust registration office postal email trustees holder bank branch account theme paid received notes".split(separator:" "){
   guard x[String(k)] is String else{throw bad}
  }
  guard let prefix=x["prefix"] as? String,ids.contains(prefix),let month=x["month"] as? String,
        month.range(of:"^[0-9]{4}-(0[1-9]|1[0-2])$",options:.regularExpression) != nil else{throw bad}
  func amount(_ key:String)throws->Double{
   guard let s=x[key] as? String,let n=Double(s),n.isFinite,n>=0,n<=199999998 else{throw bad}
   return (n*100).rounded()
  }
  guard try amount("paid") <= amount("power")+amount("rent") else{throw bad}
  if let raw=x["paymentEvents"] {
   guard let events=raw as? [Record] else{throw bad}
   var sum=0, eventIDs=Set<String>()
   for e in events {
    guard let n=e["amount"] as? Int,abs(Double(n))<=20_000_000_000,let eventID=e["id"] as? String,!eventID.isEmpty,eventIDs.insert(eventID).inserted,
          e["date"] is String,e["method"] is String,e["reference"] is String,e["recorded"] is String else{throw bad}
    sum+=n;guard sum>=0,sum<=20_000_000_000 else{throw bad}
   }
   guard Double(sum)==(try amount("paid")) else{throw bad}
  }
  if let raw=x["issuedPDF"] {
   guard let encoded=raw as? String,let bytes=Data(base64Encoded:encoded),let pdf=PDFDocument(data:bytes),pdf.pageCount>0,!pdf.isLocked,x["issuedAt"] is String else{throw bad}
  }

  if let value=x["bill"] {
   let corrupt=billError("Unreadable electricity attachment in \(prefix)-\(month). Choose another backup.")
   guard let bill=value as? Record,bill["name"] is String,let s=bill["data"] as? String,
         let bytes=Data(base64Encoded:s),let pdf=PDFDocument(data:bytes) else{throw corrupt}
   if pdf.isLocked {
    guard bill["mode"] as? String=="locked" || (bill["mode"]==nil && bill["pages"] as? Int==0) else{throw corrupt}
   }else{
    guard pdf.pageCount>0,pdf.pageCount==bill["pages"] as? Int else{throw corrupt}
    for i in 0..<pdf.pageCount {guard pdf.page(at:i)?.pageRef != nil else{throw corrupt}}
   }
  }
 }
 for x in items {
  guard seen.insert((x["prefix"] as! String)+"-"+(x["month"] as! String)).inserted else{throw bad}
 }
}

struct Recovery {
 let local:URL
 let testMode:Bool
 let fm=FileManager.default
 var drive:URL {local.appendingPathComponent("LocalSnapshots")}
 var cloud:URL {drive.appendingPathComponent("Backups")}
 var source:URL {local.appendingPathComponent("Invoices.json")}
 var receipt:URL {local.appendingPathComponent("BackupStatus.json")}
 var pauseFile:URL {local.appendingPathComponent("Backups.paused")}
 func isPaused()throws->Bool {try checkedFile(pauseFile,allowMissing:true)}
 func setPaused(_ pause:Bool)throws{
  let present=try isPaused()
  if pause && !present {try Data().write(to:pauseFile,options:.withoutOverwriting)}
  else if !pause && present {try fm.removeItem(at:pauseFile)}
 }
 func timestamp(_ time:Date)->String{
  let f=DateFormatter();f.locale=Locale(identifier:"en_US_POSIX");f.dateFormat="yyyy-MM-dd HH.mm.ss"
  return f.string(from:time)
 }
 func safetyCopy(_ data:Data)throws{
  let dir=local.appendingPathComponent("Before Restore")
  try checkedDirectory(dir,create:true)
  let url=dir.appendingPathComponent("FICTIONAL DEMO Before restore \(timestamp(Date())) \(UUID().uuidString).json")
  try checkedNewFile(url)
  try data.write(to:url,options:.withoutOverwriting)
  try checkedFile(url)
  guard try Data(contentsOf:url)==data else{throw billError("Cannot verify the pre-restore copy.")}
 }
 func verifiedName(_ name:String)throws->URL {
  guard name.range(of:"^(Demo|Manual) [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}\\.[0-9]{2}\\.[0-9]{2} [0-9A-Fa-f]{8}\\.json$",options:.regularExpression) != nil else{throw billError("Invalid local demo backup name.")}
  return cloud.appendingPathComponent(name)
 }
 func readReceipt()throws->[String:String] {
  if try checkedFile(receipt,allowMissing:true){return try JSONDecoder().decode([String:String].self,from:Data(contentsOf:receipt))}
  return [:]
 }
 func status()->[String:String]{
  do {
   var r=try readReceipt()
   r["paused"]=(try isPaused()) ? "yes":"no"
   guard let name=r["name"] else{return r}
   guard try checkedDirectory(cloud,allowMissing:true) else{throw billError("Local demo backup folder missing.")}
   let url=try verifiedName(name)
   try checkedFile(url)
   let hash=SHA256.hash(data:try Data(contentsOf:url)).map{String(format:"%02x",$0)}.joined()
   r["uploaded"]=hash==r["hash"] ? "yes":"no"
   if r["uploaded"] != "yes"{r["error"]="Local backup fingerprint changed."}
   if try checkedFile(source,allowMissing:true),let saved=r["date"].flatMap(Double.init),let modified=try? source.resourceValues(forKeys:[.contentModificationDateKey]).contentModificationDate,modified.timeIntervalSince1970>saved+1 {
    r["stale"]="yes"
   }
   return r
  }catch{return ["error":error.localizedDescription,"uploaded":"no"]}
 }
 func snapshot(manual:Bool=false,now:Date=Date())throws{
  let lock=local.appendingPathComponent("Backup.lock")
  let fd=try checkedLock(lock)
  defer{close(fd)}
  guard flock(fd,LOCK_EX)==0 else{throw billError("Backup already running.")}
  if try isPaused(),!manual{return}
  var record=try readReceipt()
  do{
   try checkedDirectory(cloud,create:true)
   try checkedFile(source)
   let bytes=try Data(contentsOf:source)
   let fingerprint=SHA256.hash(data:bytes).map{String(format:"%02x",$0)}.joined()
   let stamp=timestamp(now)
   if !manual,record["hash"]==fingerprint,record["error"]==nil,let name=record["name"],name.hasPrefix("Demo \(stamp.prefix(10)) ") {
    let previous=try verifiedName(name)
    if try checkedFile(previous,allowMissing:true),try Data(contentsOf:previous)==bytes{return}
   }
   try validateArchive(bytes)
   let name="\(manual ? "Manual":"Demo") \(stamp) \(UUID().uuidString.prefix(8)).json"
   let target=try verifiedName(name)
   try checkedNewFile(target)
   try bytes.write(to:target,options:.withoutOverwriting)
   try checkedFile(target)
   guard try Data(contentsOf:target)==bytes else{throw billError("Backup verification failed.")}
   record=["name":name,"hash":fingerprint,"date":String(now.timeIntervalSince1970)]
   try checkedFile(receipt,allowMissing:true)
   try JSONEncoder().encode(record).write(to:receipt,options:.atomic)
  }catch{
   // Never overwrite a failed link/invalid path to record an error.
   record["error"]=error.localizedDescription
   if (try? checkedFile(receipt,allowMissing:true)) != nil {
    try? JSONEncoder().encode(record).write(to:receipt,options:.atomic)
   }
   throw error
  }
 }
 // No automatic backup pruning in this public demo; keep snapshots explicit.
}
