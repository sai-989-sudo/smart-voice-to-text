import { useEffect, useRef } from "react";

const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

// Where each phrase is said, as [start, end]. Evidence can join two phrases with " / "
export const places = (transcript, phrases) => {
  const wanted = phrases.flatMap((p) => p.split(" / ")).map((p) => p.trim()).filter(Boolean).sort((a, b) => b.length - a.length);
  if (!wanted.length) return [];
  const pattern = new RegExp(`(?<![\\p{L}\\p{N}])(?:${wanted.map(escape).join("|")})(?![\\p{L}\\p{N}])`, "giu");
  return [...transcript.matchAll(pattern)].map((m) => [m.index, m.index + m[0].length]);
};

export default function Transcript({ text, insights, shown }) {
  const target = useRef(null);
  useEffect(() => target.current?.scrollIntoView?.({ block: "nearest" }), [shown]);

  const symptoms = ["symptoms", "uncertain_symptoms", "denied_symptoms", "past_symptoms", "family_history"]
    .flatMap((field) => insights[field] ?? []).map((item) => item.replace(/^[^:]+: /, "")); // "mother: diabetes"
  const layers = {
    medicine: places(text, insights.medications.map((m) => m.name)),
    symptom: places(text, symptoms),
    shown: shown ? places(text, [shown]) : [],
  };
  const edges = [...new Set([0, text.length, ...Object.values(layers).flat(2)])].sort((a, b) => a - b);
  let first = true;
  return (
    <>
      <p className="transcript">
        {edges.slice(0, -1).map((start, i) => {
          const inside = Object.keys(layers).filter((kind) => layers[kind].some(([from, to]) => from <= start && start < to));
          const words = text.slice(start, edges[i + 1]);
          if (!inside.length) return words;
          const ref = inside.includes("shown") && first ? target : undefined;
          if (ref) first = false;
          return <mark key={start} ref={ref} className={inside.join(" ")}>{words}</mark>;
        })}
      </p>
      <p className="legend">
        <mark className="medicine">Medicines</mark> and <mark className="symptom">symptoms</mark> in the record are
        highlighted. Read the plain words for anything that was missed.
      </p>
    </>
  );
}
