export const API = '/api';

export const fetchAssessment = async (filename, fw = 'dde') =>
  (await fetch(`${API}/assess/${encodeURIComponent(filename)}?framework=${fw}`)).json();

export const SEV = {
  critical: { color: "#A32D2D", bg: "#FCEBEB", fg: "#791F1F", label: "Critical" },
  high:     { color: "#D85A30", bg: "#FAECE7", fg: "#712B13", label: "High" },
  medium:   { color: "#BA7517", bg: "#FAEEDA", fg: "#633806", label: "Medium" },
  low:      { color: "#639922", bg: "#EAF3DE", fg: "#27500A", label: "Low" },
  info:     { color: "#888780", bg: "#F1EFE8", fg: "#5F5E5A", label: "Info" },
};

// Fallback tiers if frameworks API is unavailable
export const DEFAULT_TIERS = {
  open:   { label: "Open",         bg: "#EAF3DE", fg: "#27500A" },
  conf:   { label: "Confidential", bg: "#FAEEDA", fg: "#633806" },
  sens:   { label: "Sensitive",    bg: "#FCEBEB", fg: "#791F1F" },
  secret: { label: "Secret",       bg: "#EEEDFE", fg: "#3C3489" },
};
