 export function extractImageFromClipboard(clipboard) {
  if (!clipboard) {
    return { file: null, types: [] };
  }

  const files = Array.from(clipboard.files || []);
  const directImage = files.find((f) => f.type.startsWith("image/"));
  if (directImage) {
    return { file: directImage, types: Array.from(clipboard.types || []) };
  }

  if (clipboard.items) {
    for (const item of clipboard.items) {
      if (item.type.startsWith("image/")) {
        const blob = item.getAsFile();
        if (blob) {
          const parts = item.type.split("/");
          const ext = parts.at(1) || "png";
          const file = new File([blob], `pasted_image.${ext}`, {
            type: item.type
          });
          return { file, types: Array.from(clipboard.types || []) };
        }
      }
    }
  }

  return { file: null, types: Array.from(clipboard.types || []) };
}
