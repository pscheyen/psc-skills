// Counts what Apple's own vCard reader sees.  swift applecheck.swift FILE.vcf...
import Contacts
import Foundation
for p in CommandLine.arguments.dropFirst() {
  let data = try Data(contentsOf: URL(fileURLWithPath: p)); let c = try CNContactVCardSerialization.contacts(with: data)
  let expected = String(decoding: data, as: UTF8.self).components(separatedBy: "BEGIN:VCARD").count - 1
  print(c.count == expected ? "OK" : "PROBLEM", p, "cards", expected, "Apple reads", c.count, "photos", c.filter { $0.imageData != nil }.count)
}
