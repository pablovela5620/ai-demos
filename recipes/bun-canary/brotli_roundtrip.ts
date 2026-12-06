// Round trip at the settings of the SimpleRecon br sidecars (quality 11, window 24), sync and async.
import { brotliCompress, brotliCompressSync, brotliDecompressSync, constants } from "node:zlib";
import { promisify } from "node:util";

const input = Buffer.from(Array.from({ length: 20000 }, (_, i) => `row ${i} ${(i * 2654435761) % 1000}\n`).join(""));
const params = {
  [constants.BROTLI_PARAM_QUALITY]: 11,
  [constants.BROTLI_PARAM_LGWIN]: 24,
  [constants.BROTLI_PARAM_SIZE_HINT]: input.length,
};
for (const packed of [brotliCompressSync(input, { params }), await promisify(brotliCompress)(input, { params })]) {
  if (packed.length >= input.length / 2) throw new Error(`brotli did not compress: ${packed.length} of ${input.length} bytes`);
  if (!brotliDecompressSync(packed).equals(input)) throw new Error("brotli round trip changed the bytes");
}
console.log(`brotli q11 round trip ok: ${input.length} bytes`);
