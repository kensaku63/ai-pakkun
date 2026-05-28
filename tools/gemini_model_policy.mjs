const GEMINI_MODEL_ROLES = Object.freeze({
  script_standard: "gemini-3.5-flash",
  script_final_review: "gemini-3.1-pro-preview",
  review_provisional: "gemini-3-flash-preview",
  ocr_vision: "gemini-3.5-flash",
  translation: "gemini-3.5-flash",
});

const ROLE_MODEL_ENV = Object.freeze({
  script_standard: ["GEMINI_SCRIPT_MODEL"],
  script_final_review: ["GEMINI_FINAL_REVIEW_MODEL", "GEMINI_SCRIPT_FINAL_REVIEW_MODEL"],
  review_provisional: ["GEMINI_PROVISIONAL_REVIEW_MODEL", "GEMINI_REVIEW_PROVISIONAL_MODEL"],
  ocr_vision: ["GEMINI_OCR_MODEL", "GEMINI_VISION_AUDIT_MODEL"],
  translation: ["GEMINI_TRANSLATION_MODEL"],
});

const ROLE_MODELS_ENV = Object.freeze({
  script_standard: ["GEMINI_SCRIPT_MODELS"],
  script_final_review: ["GEMINI_FINAL_REVIEW_MODELS", "GEMINI_SCRIPT_FINAL_REVIEW_MODELS"],
  review_provisional: ["GEMINI_PROVISIONAL_REVIEW_MODELS", "GEMINI_REVIEW_PROVISIONAL_MODELS"],
  ocr_vision: ["GEMINI_OCR_MODELS", "GEMINI_VISION_MODELS"],
  translation: ["GEMINI_TRANSLATION_MODELS"],
});

const EMBEDDING_MODEL_EXCEPTIONS = new Set(["gemini-embedding-2"]);
const BLOCKED_MODEL_RE = new RegExp("gemini[-_]2[._-]5|gemini\\s+2[.]5|2[.]5[-_](?:pro|flash)", "i");

export function blockedGenerationFamilyLabel() {
  return "Gemini " + "2.5";
}

export function validateGeminiGenerationModel(model, source = "model") {
  const value = String(model || "").trim();
  if (!value) {
    throw new Error(`Gemini model is empty. source=${source}`);
  }
  if (EMBEDDING_MODEL_EXCEPTIONS.has(value)) {
    return value;
  }
  if (BLOCKED_MODEL_RE.test(value)) {
    throw new Error(
      `${blockedGenerationFamilyLabel()} generation models are not allowed for active Marketing Agentic RAG OS work. source=${source} model=${value}`,
    );
  }
  return value;
}

export function validateGeminiGenerationModels(models, source = "models") {
  return models.map((model) => validateGeminiGenerationModel(model, source)).filter(Boolean);
}

export function geminiModelForRole(role, env = process.env, envNames = undefined, defaultModel = undefined) {
  const names = envNames || ROLE_MODEL_ENV[role] || [];
  const override = names.map((name) => env[name]).find((value) => String(value || "").trim());
  const selected = override || defaultModel || GEMINI_MODEL_ROLES[role];
  return validateGeminiGenerationModel(selected, names.join("|") || role);
}

export function geminiModelCandidates(role, env = process.env, envNames = undefined, defaultModels = undefined) {
  const names = envNames || ROLE_MODELS_ENV[role] || [];
  const raw = names.map((name) => env[name]).find((value) => String(value || "").trim());
  const candidates = raw
    ? String(raw).split(",").map((value) => value.trim()).filter(Boolean)
    : [...(defaultModels || [GEMINI_MODEL_ROLES[role]])];
  return validateGeminiGenerationModels(candidates, names.join("|") || role);
}

export function geminiOcrModel(env = process.env) {
  return geminiModelForRole("ocr_vision", env, ["GEMINI_OCR_MODEL"]);
}

export function geminiScriptModel(env = process.env) {
  return geminiModelForRole("script_standard", env, ["GEMINI_SCRIPT_MODEL"]);
}

export function geminiTranslationModel(env = process.env) {
  return geminiModelForRole("translation", env, ["GEMINI_TRANSLATION_MODEL"]);
}

export { GEMINI_MODEL_ROLES };
