// cvss.js — CVSS v3.1 base score from a vector string.
// The formula is the specification's, not an approximation: a severity line a
// human has to defend is worth computing rather than guessing.
const AV = { N: 0.85, A: 0.62, L: 0.55, P: 0.2 };
const AC = { L: 0.77, H: 0.44 };
const PR_UNCHANGED = { N: 0.85, L: 0.62, H: 0.27 };
const PR_CHANGED = { N: 0.85, L: 0.68, H: 0.5 };
const UI = { N: 0.85, R: 0.62 };
const CIA = { H: 0.56, L: 0.22, N: 0 };

function roundUp(value) {
  const rounded = Math.round(value * 100000) / 100000;
  if (rounded % 1 === 0) return rounded;
  return Math.ceil(rounded * 10) / 10;
}

function baseScore(vector) {
  const parts = {};
  for (const piece of String(vector).replace(/^CVSS:3\.[01]\//, '').split('/')) {
    const [key, value] = piece.split(':');
    parts[key] = value;
  }
  const changed = parts.S === 'C';
  const pr = (changed ? PR_CHANGED : PR_UNCHANGED)[parts.PR];
  const exploitability = 8.22 * AV[parts.AV] * AC[parts.AC] * pr * UI[parts.UI];
  const iss = 1 - (1 - CIA[parts.C]) * (1 - CIA[parts.I]) * (1 - CIA[parts.A]);
  const impact = changed
    ? 7.52 * (iss - 0.029) - 3.25 * Math.pow(iss - 0.02, 15)
    : 6.42 * iss;
  if (impact <= 0) return { score: 0, severity: 'none', exploitability, impact };
  const raw = changed ? Math.min(1.08 * (impact + exploitability), 10) : Math.min(impact + exploitability, 10);
  const score = roundUp(raw);
  const severity = score === 0 ? 'none' : score < 4 ? 'low' : score < 7 ? 'medium' : score < 9 ? 'high' : 'critical';
  return { score, severity, exploitability: Number(exploitability.toFixed(3)), impact: Number(impact.toFixed(3)) };
}

module.exports = { baseScore };
