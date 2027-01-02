import { useState } from "react";

export const PHOTOS_EACH = 3; // the same limits as in database/app.js
export const PHOTOS_ALL = 12;

// A smaller JPEG copy. Drawing the picture again also leaves out the place and time hidden in the file.
export async function shrink(file) {
  const picture = await createImageBitmap(file);
  const scale = Math.min(1, 1600 / Math.max(picture.width, picture.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(picture.width * scale));
  canvas.height = Math.max(1, Math.round(picture.height * scale));
  const pen = canvas.getContext("2d");
  pen.fillStyle = "#fff"; // JPEG has no see-through parts
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(picture, 0, 0, canvas.width, canvas.height);
  picture.close();
  return canvas.toDataURL("image/jpeg", 0.85);
}

// Small pictures. A click makes one large, and another click makes it small again.
export default function Photos({ sources, name, onRemove }) {
  const [large, setLarge] = useState(null);
  return (
    <ul className="photos">
      {sources.map((src, i) => (
        <li key={src} className={large === src ? "large" : undefined}>
          <button type="button" aria-expanded={large === src} onClick={() => setLarge(large === src ? null : src)}>
            <img src={src} alt={`Photo ${i + 1} of ${name || "the medicine"}`} />
          </button>
          {onRemove && (
            <button type="button" className="link" aria-label={`Remove photo ${i + 1} of ${name || "the medicine"}`}
              onClick={() => onRemove(src)}>
              Remove
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}
