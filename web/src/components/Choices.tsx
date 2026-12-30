interface Props<T extends string> {
  title: string;
  note?: string;
  options: readonly (readonly [T, string])[];
  chosen: readonly T[];
  onToggle: (value: T) => void;
}

/** A row of switches. One question, answered by touching. */
export function Choices<T extends string>({ title, note, options, chosen, onToggle }: Props<T>) {
  return (
    <fieldset className="choices">
      <legend>{title}</legend>
      {note && <p className="fine">{note}</p>}
      <div className="choice-row">
        {options.map(([value, text]) => (
          <button key={value} type="button" className="choice" aria-pressed={chosen.includes(value)} onClick={() => onToggle(value)}>
            {text}
          </button>
        ))}
      </div>
    </fieldset>
  );
}
