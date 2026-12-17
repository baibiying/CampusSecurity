// 找人体关节点。常驻进程：标准输入读图片（4 字节大端长度 + JPEG），标准输出写一行 JSON。
// 用 macOS 自带的 Vision，不下载模型、不联网、不存图片。只能在 Mac 上跑；正式用换成小电脑上的识别程序，输出格式不变。
// 由 12-17 上午写的一份识别程序删减而来，那份属于正式开发前的已有成果。
import Foundation
import Vision
import ImageIO

// 顺序就是前端 live.js 里 BONES 用的编号
let order: [VNHumanBodyPoseObservation.JointName] = [
    .nose, .neck, .root, .leftShoulder, .rightShoulder, .leftElbow, .rightElbow, .leftWrist, .rightWrist,
    .leftHip, .rightHip, .leftKnee, .rightKnee, .leftAnkle, .rightAnkle,
]

func readExactly(_ n: Int) -> Data? {
    var data = Data()
    while data.count < n {
        let chunk = FileHandle.standardInput.readData(ofLength: n - data.count)
        if chunk.isEmpty { return nil }
        data.append(chunk)
    }
    return data
}

while let head = readExactly(4) {
    guard let body = readExactly(head.reduce(0) { $0 << 8 | Int($1) }) else { break }
    var answer: [String: Any] = [:]
    autoreleasepool {
        if let source = CGImageSourceCreateWithData(body as CFData, nil), let image = CGImageSourceCreateImageAtIndex(source, 0, nil) {
            let request = VNDetectHumanBodyPoseRequest()
            do {
                try VNImageRequestHandler(cgImage: image).perform([request])
                // 坐标换成 0 到 1000 的整数；没看清的关节给 null
                let found = request.results ?? []
                // 每个人认得有多清楚：15 个关节的分数取平均，0 到 1
                answer["scores"] = found.map { person in
                    Double(order.reduce(Float(0)) { $0 + ((try? person.recognizedPoint($1))?.confidence ?? 0) }) / Double(order.count)
                }
                answer["people"] = found.map { person in
                    order.map { name -> Any in
                        guard let p = try? person.recognizedPoint(name), p.confidence > 0.2 else { return NSNull() }
                        return [Int(p.location.x * 1000), Int((1 - p.location.y) * 1000)]
                    }
                }
                answer["ratio"] = Double(image.width) / Double(image.height)
            } catch { answer["error"] = "识别出错" }
        } else { answer["error"] = "图片打不开" }
    }
    let line = (try? JSONSerialization.data(withJSONObject: answer)) ?? Data("{\"error\":\"json\"}".utf8)
    FileHandle.standardOutput.write(line + Data("\n".utf8))
}
