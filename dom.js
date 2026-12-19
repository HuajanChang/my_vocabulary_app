import { t } from "./translator.js";

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function getUncheckedIndices(container) {
  return new Set(
    Array.from(container.querySelectorAll(".word-check"))
      .filter((el) => !el.checked)
      .map((el) => Number(el.dataset.index))
  );
}

export function getCheckedIndices(container) {
  return Array.from(container.querySelectorAll(".word-check:checked")).map(
    (el) => Number(el.dataset.index)
  );
}

export function restoreUncheckedIndices(container, uncheckedSet) {
  container.querySelectorAll(".word-check").forEach((el) => {
    if (uncheckedSet.has(Number(el.dataset.index))) {
      el.checked = false;
    }
  });
}

export function renderWords(container, words, allowDelete = false) {
  if (!words || words.length === 0) {
    container.innerHTML = `<p style="color:#6b7280;">${escapeHtml(t("emptyList"))}</p>`;
    return;
  }

  container.innerHTML = words
    .map(
      (w, idx) => `
      <div class="word-item">
        ${!allowDelete ? `<input type="checkbox" class="word-check" data-index="${idx}" checked />` : ""}
        <div class="word-content">
          <span class="word-num">${idx + 1}.</span><strong>${escapeHtml(w.word)}</strong> <em>(${escapeHtml(w.speech)})</em> — ${escapeHtml(w.meaning)}<br/>
          <small>${escapeHtml(t("exampleLabel"))}${escapeHtml(w.example)}<br/>${escapeHtml(t("transLabel"))}${escapeHtml(w.example_trans)}</small>
        </div>
        ${allowDelete ? `<button type="button" class="del-btn" data-index="${idx}">${escapeHtml(t("deleteBtn"))}</button>` : ""}
      </div>
    `
    )
    .join("");
}

export function applyStaticTranslations(lang) {
  document.documentElement.lang = lang;
  document.title = t("appTitle");
  document.getElementById("appTitle").textContent = t("appTitle");
  document.getElementById("apiUrlLabel").textContent = t("apiUrlLabel");
  document.getElementById("secretLabel").textContent = t("secretLabel");
  document.getElementById("secret").placeholder = t("secretPlaceholder");
  document.getElementById("tabBtnExtract").textContent = t("tabExtract");
  document.getElementById("tabBtnSaved").textContent = t("tabSaved");
  document.getElementById("clearBtn").textContent = t("clearBtn");
  document.getElementById("extractBtn").textContent = t("extractBtn");
  document.getElementById("saveBtn").textContent = t("saveBtn");
  document.getElementById("refreshSavedBtn").textContent = t("refreshSavedBtn");
}

export function updatePasteHint(pasteHintEl, file) {
  if (file) {
    pasteHintEl.textContent = t("fileLoaded", {
      name: file.name || t("clipboardFallback"),
      size: (file.size / 1024).toFixed(1)
    });
  } else {
    pasteHintEl.innerHTML = t("pasteHintHtml");
  }
}

export function showErrorMessage(container, prefixKey, message) {
  container.innerHTML = `<p style="color:#dc2626;">${escapeHtml(t(prefixKey))}${escapeHtml(message)}</p>`;
}
