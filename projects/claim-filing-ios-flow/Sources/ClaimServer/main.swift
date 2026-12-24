import Foundation
#if canImport(Glibc)
import Glibc
private let streamType = Int32(SOCK_STREAM.rawValue)
#else
import Darwin
private let streamType = SOCK_STREAM
#endif

let environment = ProcessInfo.processInfo.environment
let port = UInt16(environment["PORT"] ?? "") ?? 8080
let page = FileManager.default.contents(atPath: environment["WEB_PAGE"] ?? "web/index.html") ?? Data("page missing".utf8)
let sessions = Sessions()
let maxRequest = 8192

private final class Box: @unchecked Sendable { var data = Data() }

func respond(_ client: Int32, _ status: String, _ type: String, _ body: Data) {
    let head = "HTTP/1.1 \(status)\r\nContent-Type: \(type)\r\nContent-Length: \(body.count)\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\n"
    var out = Data(head.utf8)
    out.append(body)
    out.withUnsafeBytes { raw in
        var sent = 0
        while sent < raw.count {
            let n = send(client, raw.baseAddress! + sent, raw.count - sent, 0)
            if n <= 0 { return }
            sent += n
        }
    }
}

func readRequest(_ client: Int32) -> (line: String, body: Data)? {
    var data = Data()
    var buffer = [UInt8](repeating: 0, count: 2048)
    while data.count <= maxRequest {
        let n = recv(client, &buffer, buffer.count, 0)
        if n <= 0 { return nil }
        data.append(contentsOf: buffer[0..<n])
        guard let end = data.range(of: Data("\r\n\r\n".utf8)) else { continue }
        let head = String(decoding: data[..<end.lowerBound], as: UTF8.self).components(separatedBy: "\r\n")
        let length = head.first { $0.lowercased().hasPrefix("content-length:") }
            .flatMap { Int($0.dropFirst(15).trimmingCharacters(in: .whitespaces)) } ?? 0
        guard length >= 0, length <= maxRequest else { return nil }
        let body = data[end.upperBound...]
        if body.count >= length { return (head.first ?? "", Data(body.prefix(length))) }
    }
    return nil
}

func serve(_ client: Int32) {
    defer { close(client) }
    var timeout = timeval(tv_sec: 5, tv_usec: 0)
    setsockopt(client, SOL_SOCKET, SO_RCVTIMEO, &timeout, socklen_t(MemoryLayout<timeval>.size))
    guard let request = readRequest(client) else { return }
    let parts = request.line.split(separator: " ")
    guard parts.count >= 2 else { return }
    let path = String(parts[1].prefix { $0 != "?" })
    switch (String(parts[0]), path) {
    case ("GET", "/health"), ("HEAD", "/health"):
        respond(client, "200 OK", "application/json", Data(#"{"status":"ok"}"#.utf8))
    case ("GET", "/"), ("HEAD", "/"):
        respond(client, "200 OK", "text/html; charset=utf-8", page)
    case ("POST", "/api/app"):
        guard let command = try? JSONDecoder().decode(Command.self, from: request.body) else {
            respond(client, "400 Bad Request", "text/plain", Data("bad request".utf8))
            return
        }
        let box = Box()
        let done = DispatchSemaphore(value: 0)
        Task {
            box.data = (try? JSONEncoder().encode(await sessions.handle(command))) ?? Data()
            done.signal()
        }
        done.wait()
        respond(client, "200 OK", "application/json", box.data)
    default:
        respond(client, "404 Not Found", "text/plain", Data("not found".utf8))
    }
}

signal(SIGPIPE, SIG_IGN)
let listener = socket(AF_INET, streamType, 0)
var yes: Int32 = 1
setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &yes, socklen_t(MemoryLayout<Int32>.size))
var address = sockaddr_in()
address.sin_family = sa_family_t(AF_INET)
address.sin_port = port.bigEndian
let bound = withUnsafePointer(to: &address) {
    $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { bind(listener, $0, socklen_t(MemoryLayout<sockaddr_in>.size)) }
}
guard bound == 0, listen(listener, 64) == 0 else { fatalError("cannot listen on port \(port)") }
FileHandle.standardError.write(Data("listening on \(port)\n".utf8))
let workers = DispatchSemaphore(value: 32)
while true {
    let client = accept(listener, nil, nil)
    if client < 0 { continue }
    workers.wait()
    Thread.detachNewThread {
        serve(client)
        workers.signal()
    }
}
