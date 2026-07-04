import { useState } from "react";
import { generateNda, triggerDownload } from "./lib/generateNda.js";

const INITIAL_ANSWERS = {
  disclosing_party: "",
  receiving_party: "",
  effective_date: "",
  purpose: "",
  term_months: 12,
  governing_city: "",
  is_mutual: false,
  include_non_solicitation: false,
  include_penalty: false,
  penalty_amount_eur: "",
};

export default function App() {
  const [answers, setAnswers] = useState(INITIAL_ANSWERS);
  const [status, setStatus] = useState("idle");
  const [errorMessage, setErrorMessage] = useState("");

  const updateField = (field, fieldValue) => {
    setAnswers((previous) => ({ ...previous, [field]: fieldValue }));
  };

  const handleSubmit = async (submitEvent) => {
    submitEvent.preventDefault();
    setStatus("working");
    setErrorMessage("");

    // Shape the payload to the API contract: penalty amount travels only when
    // the clause is switched on, otherwise null.
    const payload = {
      ...answers,
      term_months: Number(answers.term_months),
      penalty_amount_eur: answers.include_penalty ? Number(answers.penalty_amount_eur) : null,
    };

    try {
      const docxBlob = await generateNda(payload);
      const filename = `nda-${answers.receiving_party || "agreement"}.docx`;
      triggerDownload(docxBlob, filename);
      setStatus("done");
    } catch (generationError) {
      setErrorMessage(generationError.message);
      setStatus("error");
    }
  };

  return (
    <main className="page">
      <header className="page__header">
        <h1>NDA Generator</h1>
        <p>
          Conditional form &rarr; REST API &rarr; assembled Word document. Toggles switch whole
          clauses on and off in the generated file.
        </p>
      </header>

      <form className="form" onSubmit={handleSubmit}>
        <label className="field">
          <span>Disclosing party</span>
          <input
            required
            value={answers.disclosing_party}
            onChange={(changeEvent) => updateField("disclosing_party", changeEvent.target.value)}
          />
        </label>

        <label className="field">
          <span>Receiving party</span>
          <input
            required
            value={answers.receiving_party}
            onChange={(changeEvent) => updateField("receiving_party", changeEvent.target.value)}
          />
        </label>

        <div className="field-row">
          <label className="field">
            <span>Effective date</span>
            <input
              required
              type="date"
              value={answers.effective_date}
              onChange={(changeEvent) => updateField("effective_date", changeEvent.target.value)}
            />
          </label>

          <label className="field">
            <span>Term (months)</span>
            <input
              required
              type="number"
              min="1"
              max="120"
              value={answers.term_months}
              onChange={(changeEvent) => updateField("term_months", changeEvent.target.value)}
            />
          </label>

          <label className="field">
            <span>Governing city</span>
            <input
              required
              value={answers.governing_city}
              onChange={(changeEvent) => updateField("governing_city", changeEvent.target.value)}
            />
          </label>
        </div>

        <label className="field">
          <span>Purpose of disclosure</span>
          <textarea
            required
            rows={2}
            value={answers.purpose}
            onChange={(changeEvent) => updateField("purpose", changeEvent.target.value)}
          />
        </label>

        <fieldset className="toggles">
          <legend>Clauses</legend>

          <label className="toggle">
            <input
              type="checkbox"
              checked={answers.is_mutual}
              onChange={(changeEvent) => updateField("is_mutual", changeEvent.target.checked)}
            />
            <span>Mutual agreement (both parties disclose)</span>
          </label>

          <label className="toggle">
            <input
              type="checkbox"
              checked={answers.include_non_solicitation}
              onChange={(changeEvent) =>
                updateField("include_non_solicitation", changeEvent.target.checked)
              }
            />
            <span>Include non-solicitation clause</span>
          </label>

          <label className="toggle">
            <input
              type="checkbox"
              checked={answers.include_penalty}
              onChange={(changeEvent) => updateField("include_penalty", changeEvent.target.checked)}
            />
            <span>Include liquidated-damages clause</span>
          </label>

          {answers.include_penalty && (
            <label className="field field--nested">
              <span>Penalty amount (EUR)</span>
              <input
                required
                type="number"
                min="0"
                step="0.01"
                value={answers.penalty_amount_eur}
                onChange={(changeEvent) =>
                  updateField("penalty_amount_eur", changeEvent.target.value)
                }
              />
            </label>
          )}
        </fieldset>

        <button type="submit" disabled={status === "working"}>
          {status === "working" ? "Generating…" : "Generate Word document"}
        </button>

        {status === "done" && <p className="notice notice--ok">Document downloaded.</p>}
        {status === "error" && <p className="notice notice--error">{errorMessage}</p>}
      </form>
    </main>
  );
}
