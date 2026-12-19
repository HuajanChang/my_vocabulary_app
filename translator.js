import { APP_CONFIG } from "./config.js";
import { I18N } from "./i18n.js";

let currentLang =
  localStorage.getItem(APP_CONFIG.storageKeys.lang) || APP_CONFIG.defaultLang;
if (!I18N[currentLang]) {
  currentLang = APP_CONFIG.defaultLang;
}

export function getLanguage() {
  return currentLang;
}

export function saveLanguage(lang) {
  if (!I18N[lang]) return false;
  currentLang = lang;
  localStorage.setItem(APP_CONFIG.storageKeys.lang, lang);
  return true;
}

export function t(key, vars = {}) {
  const fallback = I18N[APP_CONFIG.defaultLang];
  let text = I18N[currentLang]?.[key] ?? fallback[key] ?? key;
  for (const [k, v] of Object.entries(vars)) {
    text = text.replaceAll(`{${k}}`, v);
  }
  return text;
}
