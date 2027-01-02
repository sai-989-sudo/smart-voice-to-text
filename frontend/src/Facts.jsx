import { useState } from "react";
import { medicineFacts } from "./api";

const ROUTES = {
  oral: "taken by mouth", topical: "put on the skin", nasal: "used in the nose", "respiratory (inhalation)": "breathed in",
  intravenous: "injected into a vein", intramuscular: "injected into a muscle", subcutaneous: "injected under the skin",
};
const SERIOUS = "Serious warning";
const USE = "What it is for";
const NOT_FOR = "Who must not take it";
const ASK = "Ask a doctor first";
const PARTS = [SERIOUS, USE, NOT_FOR, "Warnings", ASK, "Other medicines", "Pregnancy"]; // the order on the page
const LONG = 700; // a longer "What it is for" starts closed, with its whole text inside

// What a medicine is for and who must not take it, in the label's own words. Only to read: it changes nothing in the record.
export default function Facts({ name, dose }) {
  const [found, setFound] = useState(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(false);

  async function toggle() {
    setOpen(!open);
    if (open || found) return;
    setError("");
    try {
      setFound(await medicineFacts(name, dose));
    } catch (err) {
      setError(err.message);
    }
  }
  return (
    <div className="wide">
      <button type="button" className="link" aria-expanded={open} aria-label={`Facts about ${name}`} onClick={toggle}>
        Facts
      </button>
      {open && error && <p role="alert" className="problem">{error}</p>}
      {open && found && <Card found={found} name={name} />}
    </div>
  );
}

function Card({ found, name }) {
  const { ingredients, unsure, brand, incomplete } = found;
  if (ingredients.length === 0) return <div className="facts"><Nothing name={name} /></div>;
  return (
    <div className="facts">
      {unsure ? (
        <p>
          <strong>{name} is sold with different ingredients.</strong> Read the pack, then open each ingredient that is on it.
          {incomplete && " This list may not be complete."}
        </p>
      ) : brand && (
        <p>
          <strong>{name}: {ingredients.map((i) => i.name).join(" + ")}.</strong> Compare this with the pack: the app knows at
          most two ingredients for each product.
        </p>
      )}
      {!unsure && ingredients.length > 1 && <p>Each ingredient is described alone. Nothing here is about taking them together.</p>}
      {ingredients.map(({ name: ingredient, facts }) =>
        unsure || ingredients.length > 1 ? (
          <details key={ingredient}>
            <summary>{ingredient}</summary>
            <Label name={ingredient} facts={facts} />
          </details>
        ) : <Label key={ingredient} name={ingredient} facts={facts} alone />)}
    </div>
  );
}

const Nothing = ({ name }) => <p>No trusted information found for {name}. That does not mean it is safe.</p>;

function Label({ name, facts, alone }) {
  if (!facts) return <Nothing name={name} />;
  const missing = PARTS.filter((part) => ![SERIOUS, ASK].includes(part) && !facts.sections[part]);
  const day = new Date(`${facts.date}T00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
  return (
    <>
      {(alone || facts.us_name !== name) && <h4>{name}{facts.us_name !== name && `, called ${facts.us_name} in the US`}</h4>}
      {PARTS.filter((part) => facts.sections[part]).map((part) => [part, facts.sections[part]]).map(([title, text]) => title === SERIOUS ? (
        <p key={title} className="serious"><strong>{title}.</strong> {text}</p>
      ) : (
        <details key={title} open={title === NOT_FOR || (title === USE && text.length <= LONG)}>
          <summary>{title}</summary>
          <p>{text}</p>
        </details>
      ))}
      {missing.length > 0 && (
        <p>This label has no separate part called: {missing.join(", ")}. That does not mean it is safe. Read the original.</p>
      )}
      <p>
        <small>
          Official US label for the form {facts.route.split(", ").map((r) => ROUTES[r] ?? r).join(" or ")}, {day}.{" "}
          <a href={facts.url} target="_blank" rel="noreferrer">Open the original</a> (needs the internet). Indian advice can
          differ. This does not replace a doctor’s decision.
        </small>
      </p>
    </>
  );
}
