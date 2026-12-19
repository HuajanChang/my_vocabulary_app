function buildHeaders(secret, isJson = false) {
  const headers = { "X-App-Secret": secret };
  if (isJson) {
    headers["Content-Type"] = "application/json";
  }
  return headers;
}

export async function extractWordsRequest({
  baseUrl,
  secret,
  file,
  avoidWords = [],
  fallbackError = "Extraction failed"
}) {
  const formData = new FormData();
  formData.append("file", file);

  for (const word of avoidWords) {
    if (word) {
      formData.append("avoid_words_list", word);
    }
  }

  const res = await fetch(`${baseUrl}/extract-words`, {
    method: "POST",
    headers: buildHeaders(secret, false),
    body: formData
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || fallbackError);
  return data;
}

export async function saveWordsRequest({
  baseUrl,
  secret,
  payload,
  fallbackError = "Save failed"
}) {
  const res = await fetch(`${baseUrl}/words`, {
    method: "POST",
    headers: buildHeaders(secret, true),
    body: JSON.stringify(payload)
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || fallbackError);
  return data;
}

export async function fetchSavedWordsRequest({
  baseUrl,
  secret,
  fallbackError = "Load failed"
}) {
  const res = await fetch(`${baseUrl}/words`, {
    headers: buildHeaders(secret, false)
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || fallbackError);
  return data;
}

export async function deleteWordRequest({
  baseUrl,
  secret,
  word,
  meaning,
  fallbackError = "Delete failed"
}) {
  const query = `word=${encodeURIComponent(word)}&meaning=${encodeURIComponent(meaning)}`;
  const res = await fetch(`${baseUrl}/words?${query}`, {
    method: "DELETE",
    headers: buildHeaders(secret, false)
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || fallbackError);
  }
}
