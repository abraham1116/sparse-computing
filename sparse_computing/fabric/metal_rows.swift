// Persistent Metal host: compiles one generated kernel once, then computes ranges of rows on request.
// usage: metal_rows <msl_file> <kernel_name> <n> [int:<v> | float:<v> ...]
// stdin: one line "row0 row1" per request. stdout: (row1-row0)*n uint32 values. stderr, first line: the device name.
import Foundation
import Metal

func fail(_ m: String) -> Never { FileHandle.standardError.write((m + "\n").data(using: .utf8)!); exit(1) }

let a = CommandLine.arguments
if a.count < 4 { fail("usage") }
guard let src = try? String(contentsOfFile: a[1], encoding: .utf8) else { fail("cannot read msl") }
let name = a[2], n = Int(a[3])!
guard let dev = MTLCreateSystemDefaultDevice() ?? MTLCopyAllDevices().first else { fail("no Metal device") }
let lib: MTLLibrary
// Metal's default "fast math" may reorder and fuse floating-point operations; off, so the GPU computes what was written.
let options = MTLCompileOptions()
options.fastMathEnabled = false
do { lib = try dev.makeLibrary(source: src, options: options) } catch { fail("shader compile failed: \(error)".replacingOccurrences(of: "\n", with: " ")) }
guard let fn = lib.makeFunction(name: name) else { fail("kernel not found") }
let pipe = try! dev.makeComputePipelineState(function: fn)
let out = dev.makeBuffer(length: n * n * 4, options: .storageModeShared)!
let queue = dev.makeCommandQueue()!
FileHandle.standardError.write((dev.name + "\n").data(using: .utf8)!)

while let line = readLine() {
    let p = line.split(separator: " ").compactMap { Int($0) }
    if p.count != 2 || p[0] < 0 || p[1] > n || p[0] >= p[1] { fail("bad row range") }
    var nn = Int32(n), r0 = Int32(p[0]), r1 = Int32(p[1])
    let cb = queue.makeCommandBuffer()!
    let enc = cb.makeComputeCommandEncoder()!
    enc.setComputePipelineState(pipe)
    enc.setBuffer(out, offset: 0, index: 0)
    enc.setBytes(&nn, length: 4, index: 1)
    for (k, spec) in a[4...].enumerated() {
        let parts = spec.split(separator: ":", maxSplits: 1).map(String.init)
        if parts[0] == "int" { var v = Int32(parts[1])!; enc.setBytes(&v, length: 4, index: 2 + k) }
        else { var v = Float(parts[1])!; enc.setBytes(&v, length: 4, index: 2 + k) }
    }
    enc.setBytes(&r0, length: 4, index: 29)
    enc.setBytes(&r1, length: 4, index: 30)
    let w = pipe.threadExecutionWidth
    let h = pipe.maxTotalThreadsPerThreadgroup / w
    enc.dispatchThreadgroups(MTLSize(width: (n + w - 1) / w, height: (p[1] - p[0] + h - 1) / h, depth: 1),
                             threadsPerThreadgroup: MTLSize(width: w, height: h, depth: 1))
    enc.endEncoding(); cb.commit(); cb.waitUntilCompleted()
    if cb.status != .completed { fail("GPU command failed: \(String(describing: cb.error))") }
    FileHandle.standardOutput.write(Data(bytes: out.contents() + p[0] * n * 4, count: (p[1] - p[0]) * n * 4))
}
