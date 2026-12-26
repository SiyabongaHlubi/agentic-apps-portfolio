// Reject pre-existing symbolic links, non-regular files and hard-linked state.
// This is a local-demo safeguard, not a security boundary against concurrent
// malicious same-user filesystem changes.
import Foundation
import Darwin

func unsafeStorage(_ url: URL) -> NSError {
 NSError(domain:"DemoStorage", code:1, userInfo:[NSLocalizedDescriptionKey:"Unsafe demo storage or export path: " + url.lastPathComponent])
}

@discardableResult
func checkedDirectory(_ url: URL, create: Bool = false, allowMissing: Bool = false) throws -> Bool {
 guard url.isFileURL, url.path.hasPrefix("/"), !url.pathComponents.contains("..") else { throw unsafeStorage(url) }
 var current=URL(fileURLWithPath:"/",isDirectory:true)
 for part in url.pathComponents.dropFirst() {
  current.appendPathComponent(part,isDirectory:true)
  var info=stat()
  if lstat(current.path,&info) != 0 {
   guard errno==ENOENT else {throw unsafeStorage(current)}
   if create {
    guard mkdir(current.path,0o700)==0 || errno==EEXIST else {throw unsafeStorage(current)}
    guard lstat(current.path,&info)==0 else {throw unsafeStorage(current)}
   } else if allowMissing {return false}
   else {throw unsafeStorage(current)}
  }
  guard (info.st_mode & mode_t(S_IFMT)) == mode_t(S_IFDIR) else {throw unsafeStorage(current)}
 }
 return true
}

@discardableResult
func checkedFile(_ url: URL, allowMissing: Bool = false) throws -> Bool {
 guard url.isFileURL, !url.lastPathComponent.isEmpty, !url.pathComponents.contains("..") else {throw unsafeStorage(url)}
 try checkedDirectory(url.deletingLastPathComponent())
 var info=stat()
 if lstat(url.path,&info) != 0 {
  if errno==ENOENT && allowMissing {return false}
  throw unsafeStorage(url)
 }
 guard (info.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG), info.st_nlink==1 else {throw unsafeStorage(url)}
 return true
}

func checkedLock(_ url: URL) throws -> Int32 {
 try checkedFile(url,allowMissing:true)
 let fd=open(url.path,O_CREAT|O_RDWR|O_NOFOLLOW,0o600)
 guard fd>=0 else {throw unsafeStorage(url)}
 var info=stat()
 guard fstat(fd,&info)==0,(info.st_mode & mode_t(S_IFMT))==mode_t(S_IFREG),info.st_nlink==1 else {close(fd);throw unsafeStorage(url)}
 return fd
}

func checkedNewFile(_ url: URL)throws {
 guard try !checkedFile(url,allowMissing:true) else {throw unsafeStorage(url)}
}
