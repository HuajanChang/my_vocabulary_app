import { APP_CONFIG } from "./config.js";
import {
  extractWordsRequest,
  saveWordsRequest,
  fetchSavedWordsRequest,
  deleteWordRequest
} from "./api.js";
import { getLanguage, saveLanguage, t } from "./translator.js";
import { extractImageFromClipboard } from "./clipboard.js";
import {
  getUncheckedIndices,
  getCheckedIndices,
  restoreUncheckedIndices,
  renderWords,
  applyStaticTranslations,
  updatePasteHint,
  showErrorMessage
} from "./dom.js";

let latestExtractedData = null;
let selectedFile = null;
let savedWordsCache = [];
let hasLoadedSavedOnce = false;

const baseUrlInput = document.getElementById("baseUrl");
const secretInput = document.getElementById("secret");
const langSelect = document.getElementById("langSelect");
const statusBox = document.getElementById("statusBox");
const previewList = document.getElementById("previewList");
const savedList = document.getElementById("savedList");
const pasteZone = document.getElementById("pasteZone");
const pasteHint = document.getElementById("pasteHint");
const imgPreview = document.getElementById("imgPreview");
const fileInput = document.getElementById("fileInput");
const extractBtn = document.getElementById("extractBtn");
const saveBtn = document.getElementById("saveBtn");

fileInput.setAttribute("accept", APP_CONFIG.acceptedMimeTypes.join(","));
baseUrlInput.value =
  localStorage.getItem(APP_CONFIG.storageKeys.apiUrl) || APP_CONFIG.defaultApiUrl;
secretInput.value =
  localStorage.getItem(APP_CONFIG.storageKeys.secret) || "";

function getNormalizedBaseUrl() {
  return baseUrlInput.value.trim().replace(/\/$/, "");
}

function saveConfig() {
  localStorage.setItem(APP_CONFIG.storageKeys.apiUrl, getNormalizedBaseUrl());
  localStorage.setItem(APP_CONFIG.storageKeys.secret, secretInput.value);
}

function setLanguage(lang) {
  if (!saveLanguage(lang)) return;
  langSelect.value = lang;
  applyStaticTranslations(lang);
  updatePasteHint(pasteHint, selectedFile);

  if (!latestExtractedData) {
    statusBox.textContent = t("statusReady");
  } else {
    const uncheckedSet = getUncheckedIndices(previewList);
    renderWords(previewList, latestExtractedData.vocabularylist, false);
    restoreUncheckedIndices(previewList, uncheckedSet);
  }

  if (hasLoadedSavedOnce) {
    renderWords(savedList, savedWordsCache, true);
  }
}

function switchTab(tab) {
  const isExtract = tab === "extract";
  document.getElementById("tabExtract").classList.toggle("active", isExtract);
  document.getElementById("tabSaved").classList.toggle("active", !isExtract);
  document.getElementById("tabBtnExtract").classList.toggle("active", isExtract);
  document.getElementById("tabBtnSaved").classList.toggle("active", !isExtract);

  if (!isExtract && !hasLoadedSavedOnce) {
    loadSavedWords();
  }
}

function handleFileSelect(file) {
  if (!file) return;
  selectedFile = file;
  pasteZone.classList.add("has-file");
  updatePasteHint(pasteHint, selectedFile);

  if (imgPreview.src.startsWith("blob:")) {
    URL.revokeObjectURL(imgPreview.src);
  }

  if (file.type.startsWith("image/")) {
    imgPreview.src = URL.createObjectURL(file);
    imgPreview.style.display = "block";
  } else {
    imgPreview.removeAttribute("src");
    imgPreview.style.display = "none";
  }
}

function clearPreviewList() {
  latestExtractedData = null;
  previewList.innerHTML = "";
  saveBtn.disabled = true;
  statusBox.textContent = t("statusCleared");
}

async function extractWords() {
  if (!selectedFile) {
    alert(t("needFile"));
    return;
  }

  saveConfig();
  const prevList = latestExtractedData?.vocabularylist || [];
  const uncheckedSet = getUncheckedIndices(previewList);

  extractBtn.disabled = true;
  saveBtn.disabled = true;
  statusBox.textContent = t("analyzing");

  try {
    const data = await extractWordsRequest({
      baseUrl: getNormalizedBaseUrl(),
      secret: secretInput.value,
      file: selectedFile,
      avoidWords: prevList.map((item) => item.word),
      fallbackError: t("extractFailed")
    });

    const newWords = data.vocabularylist || [];
    const mergedList = [...prevList, ...newWords];
    latestExtractedData = { ...data, vocabularylist: mergedList };

    renderWords(previewList, mergedList, false);
    restoreUncheckedIndices(previewList, uncheckedSet);
    previewList.scrollTop = previewList.scrollHeight;

    statusBox.textContent = t("extractSuccess", {
      added: newWords.length,
      total: mergedList.length
    });
    saveBtn.disabled = mergedList.length === 0;
  } catch (err) {
    statusBox.textContent = `${t("errPrefix")}${err.message}`;
    saveBtn.disabled = prevList.length === 0;
  } finally {
    extractBtn.disabled = false;
  }
}

async function saveWords() {
  if (!latestExtractedData) return;

  const checkedIndices = getCheckedIndices(previewList);
  if (checkedIndices.length === 0) {
    alert(t("needCheck"));
    return;
  }

  saveConfig();
  const payload = {
    ...latestExtractedData,
    vocabularylist: checkedIndices.map((i) => latestExtractedData.vocabularylist.at(i))
  };

  saveBtn.disabled = true;
  statusBox.textContent = t("saving");

  try {
    const data = await saveWordsRequest({
      baseUrl: getNormalizedBaseUrl(),
      secret: secretInput.value,
      payload,
      fallbackError: t("saveFailed")
    });

    statusBox.textContent = t("saveSuccess", {
      checked: checkedIndices.length,
      saved: (data.vocabularylist || []).length
    });
    loadSavedWords();
  } catch (err) {
    statusBox.textContent = `${t("saveErrPrefix")}${err.message}`;
    saveBtn.disabled = false;
  }
}

async function loadSavedWords() {
  saveConfig();
  savedList.innerHTML = `<p>${t("loading")}</p>`;

  try {
    const data = await fetchSavedWordsRequest({
      baseUrl: getNormalizedBaseUrl(),
      secret: secretInput.value,
      fallbackError: t("loadFailed")
    });
    hasLoadedSavedOnce = true;
    savedWordsCache = data.vocabularylist || [];
    renderWords(savedList, savedWordsCache, true);
  } catch (err) {
    showErrorMessage(savedList, "loadErrPrefix", err.message);
  }
}

async function deleteWordAtIndex(index) {
  const entry = savedWordsCache.at(index);
  if (!entry || !confirm(t("confirmDelete"))) return;

  saveConfig();
  try {
    await deleteWordRequest({
      baseUrl: getNormalizedBaseUrl(),
      secret: secretInput.value,
      word: entry.word,
      meaning: entry.meaning,
      fallbackError: t("deleteFailed")
    });
    loadSavedWords();
  } catch (err) {
    alert(`${t("delErrPrefix")}${err.message}`);
  }
}

langSelect.addEventListener("change", (event) => setLanguage(event.target.value));
document.getElementById("tabBtnExtract").addEventListener("click", () => switchTab("extract"));
document.getElementById("tabBtnSaved").addEventListener("click", () => switchTab("saved"));
document.getElementById("clearBtn").addEventListener("click", clearPreviewList);
document.getElementById("refreshSavedBtn").addEventListener("click", loadSavedWords);
extractBtn.addEventListener("click", extractWords);
saveBtn.addEventListener("click", saveWords);

pasteZone.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", (event) => {
  handleFileSelect(event.target.files?.item(0));
});

savedList.addEventListener("click", (event) => {
  const btn = event.target.closest(".del-btn");
  if (!btn) return;
  deleteWordAtIndex(Number(btn.dataset.index));
});

window.addEventListener("paste", (event) => {
  const { file, types } = extractImageFromClipboard(event.clipboardData);
  if (file) {
    event.preventDefault();
    handleFileSelect(file);
    return;
  }

  const tag = document.activeElement?.tagName;
  if (tag !== "INPUT" && tag !== "TEXTAREA") {
    statusBox.textContent = t("noImageInClipboard", {
      types: types.join(", ") || t("noTypes")
    });
  }
});

setLanguage(getLanguage());
