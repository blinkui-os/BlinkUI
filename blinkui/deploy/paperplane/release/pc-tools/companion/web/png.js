// Box art for the device's info screen: fit inside 280x400 (never enlarged), 256 colours, indexed PNG.
// Done in the browser so the helper needs no image library.
const ART_W = 280, ART_H = 400;

async function artToPng(bytes) {
  const bmp = await createImageBitmap(new Blob([bytes]));
  const k = Math.min(1, ART_W / bmp.width, ART_H / bmp.height);
  const w = Math.max(1, Math.round(bmp.width * k)), h = Math.max(1, Math.round(bmp.height * k));
  const cv = new OffscreenCanvas(w, h), cx = cv.getContext("2d");
  cx.imageSmoothingQuality = "high";
  cx.fillStyle = "#000"; cx.fillRect(0, 0, w, h);  // transparent parts become black, like the menu
  cx.drawImage(bmp, 0, 0, w, h);
  const px = cx.getImageData(0, 0, w, h).data;
  const { palette, index } = quantize(px, w * h, 256);
  return encodePng(w, h, palette, index);
}

// median cut
function quantize(px, n, max) {
  const all = new Uint32Array(n);
  for (let i = 0; i < n; i++) all[i] = (px[i * 4] << 16) | (px[i * 4 + 1] << 8) | px[i * 4 + 2];
  const boxes = [all];
  const range = b => {
    let lo = [255, 255, 255], hi = [0, 0, 0];
    for (const c of b) { const v = [c >> 16, (c >> 8) & 255, c & 255]; for (let j = 0; j < 3; j++) { if (v[j] < lo[j]) lo[j] = v[j]; if (v[j] > hi[j]) hi[j] = v[j]; } }
    const d = [hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]];
    const ch = d.indexOf(Math.max(...d));
    return { ch, size: d[ch] };
  };
  while (boxes.length < max) {
    let bi = -1, best = 0, bch = 0;
    for (let i = 0; i < boxes.length; i++) {
      if (boxes[i].length < 2) continue;
      const r = range(boxes[i]);
      const score = r.size * Math.log2(boxes[i].length + 1);
      if (score > best) { best = score; bi = i; bch = r.ch; }
    }
    if (bi < 0) break;
    const shift = [16, 8, 0][bch];
    const b = boxes[bi].sort((a, c) => ((a >> shift) & 255) - ((c >> shift) & 255));
    const mid = b.length >> 1;
    boxes.splice(bi, 1, b.subarray(0, mid), b.subarray(mid));
  }
  const palette = boxes.map(b => {
    let r = 0, g = 0, bl = 0;
    for (const c of b) { r += c >> 16; g += (c >> 8) & 255; bl += c & 255; }
    return [Math.round(r / b.length), Math.round(g / b.length), Math.round(bl / b.length)];
  });
  const cache = new Map(), index = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const c = all[i];
    let hit = cache.get(c);
    if (hit === undefined) {
      const r = c >> 16, g = (c >> 8) & 255, b = c & 255;
      let bd = 1e9;
      for (let j = 0; j < palette.length; j++) {
        const p = palette[j], d = (p[0] - r) ** 2 + (p[1] - g) ** 2 + (p[2] - b) ** 2;
        if (d < bd) { bd = d; hit = j; }
      }
      cache.set(c, hit);
    }
    index[i] = hit;
  }
  return { palette, index };
}

const CRC_T = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function crc32(buf) { let c = 0xffffffff; for (const b of buf) c = CRC_T[(c ^ b) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }

function chunk(type, data) {
  const out = new Uint8Array(12 + data.length), dv = new DataView(out.buffer);
  dv.setUint32(0, data.length);
  for (let i = 0; i < 4; i++) out[4 + i] = type.charCodeAt(i);
  out.set(data, 8);
  dv.setUint32(8 + data.length, crc32(out.subarray(4, 8 + data.length)));
  return out;
}

async function encodePng(w, h, palette, index) {
  const ihdr = new Uint8Array(13), dv = new DataView(ihdr.buffer);
  dv.setUint32(0, w); dv.setUint32(4, h); ihdr[8] = 8; ihdr[9] = 3;  // 8-bit, palette
  const plte = new Uint8Array(palette.length * 3);
  palette.forEach((p, i) => plte.set(p, i * 3));
  const raw = new Uint8Array((w + 1) * h);
  for (let y = 0; y < h; y++) raw.set(index.subarray(y * w, y * w + w), y * (w + 1) + 1);  // filter 0 per row
  const z = new Uint8Array(await new Response(new Blob([raw]).stream().pipeThrough(new CompressionStream("deflate"))).arrayBuffer());
  const sig = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]);
  return new Blob([sig, chunk("IHDR", ihdr), chunk("PLTE", plte), chunk("IDAT", z), chunk("IEND", new Uint8Array())], { type: "image/png" });
}
