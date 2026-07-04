// Posts the form answers to the backend and returns the generated .docx as a
// Blob. Throws an Error carrying the server's validation detail so the form can
// surface it to the user.

const DOCX_ENDPOINT = "/api/documents/nda";

export async function generateNda(answers) {
  const ndaResponse = await fetch(DOCX_ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(answers),
  });

  if (!ndaResponse.ok) {
    const problem = await ndaResponse.json().catch(() => null);
    const detail = problem?.detail ?? `Request failed with status ${ndaResponse.status}`;
    throw new Error(typeof detail === "string" ? detail : "The form contains invalid values.");
  }

  return ndaResponse.blob();
}

export function triggerDownload(docxBlob, filename) {
  const objectUrl = URL.createObjectURL(docxBlob);
  const downloadLink = document.createElement("a");
  downloadLink.href = objectUrl;
  downloadLink.download = filename;
  document.body.appendChild(downloadLink);
  downloadLink.click();
  downloadLink.remove();
  URL.revokeObjectURL(objectUrl);
}
