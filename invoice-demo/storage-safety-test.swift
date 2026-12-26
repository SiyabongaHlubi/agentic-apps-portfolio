// Run from demo root: cat DemoStorage.swift storage-safety-test.swift | swift -
let fm=FileManager.default
guard let resolved=realpath(fm.temporaryDirectory.path,nil) else {fatalError("No temporary directory")}
let physicalTemp=String(cString:resolved);free(resolved)
let temp=URL(fileURLWithPath:physicalTemp,isDirectory:true).appendingPathComponent("invoice-demo-storage-test-"+UUID().uuidString)
try fm.createDirectory(at:temp,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
defer {try? fm.removeItem(at:temp)}
func mustRefuse(_ action:()throws->Void) {
 do {try action();fatalError("Unexpected unsafe storage success")} catch {}
}
let outside=temp.appendingPathComponent("outside")
let app=temp.appendingPathComponent("app")
try checkedDirectory(outside,create:true);try checkedDirectory(app,create:true)
let sentinel=outside.appendingPathComponent("sentinel")
try Data("unchanged".utf8).write(to:sentinel,options:.withoutOverwriting)
let link=app.appendingPathComponent("subdir")
try fm.createSymbolicLink(at:link,withDestinationURL:outside)
mustRefuse {try checkedDirectory(link,create:true)}
mustRefuse {try checkedNewFile(link.appendingPathComponent("new"))}
let file=app.appendingPathComponent("Invoices.json")
try fm.createSymbolicLink(at:file,withDestinationURL:sentinel)
mustRefuse {try checkedFile(file)}
mustRefuse {try checkedNewFile(file)}
mustRefuse {_ = try checkedLock(file)}
let hard=app.appendingPathComponent("hard")
try fm.linkItem(at:sentinel,to:hard)
mustRefuse {try checkedFile(hard)}
let dangling=app.appendingPathComponent("missing")
try fm.createSymbolicLink(at:dangling,withDestinationURL:outside.appendingPathComponent("never"))
mustRefuse {try checkedFile(dangling,allowMissing:true)}
let safe=app.appendingPathComponent("safe")
try checkedNewFile(safe);try Data("example".utf8).write(to:safe,options:.withoutOverwriting)
try checkedFile(safe);mustRefuse {try checkedNewFile(safe)}
let lock=try checkedLock(app.appendingPathComponent("lock"));close(lock)
let intact=try Data(contentsOf:sentinel)==Data("unchanged".utf8)
precondition(intact)
let outsideNames=try fm.contentsOfDirectory(atPath:outside.path)
precondition(outsideNames==["sentinel"])
print("PASS: real symlink/dangling-link/hard-link/lock/export guards; outside temporary fixture unchanged")
