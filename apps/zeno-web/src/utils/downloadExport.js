/** Download a blob export from the API with proper filename extraction. */

export async function downloadBlobResponse(response, fallbackName) {
  const blob = response.data;
  if (!(blob instanceof Blob) || blob.size === 0) {
    throw new Error('Export file was empty');
  }

  // JSON error responses come back as blobs when responseType is 'blob'
  if (blob.type?.includes('json') || blob.type?.includes('text/html')) {
    const text = await blob.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.message || err.error || 'Export failed');
    } catch (parseErr) {
      if (parseErr instanceof Error && parseErr.message !== 'Export failed') throw parseErr;
      throw new Error(text.slice(0, 200) || 'Export failed');
    }
  }

  let filename = fallbackName;
  const disposition = response.headers?.['content-disposition'];
  if (disposition) {
    const match = disposition.match(/filename\*?=(?:UTF-8''|")?([^";]+)/i);
    if (match?.[1]) filename = decodeURIComponent(match[1].replace(/"/g, ''));
  }

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function datePresetRange(preset) {
  const now = new Date();
  const y = now.getFullYear();
  const m = now.getMonth();
  const pad = (d) => d.toISOString().slice(0, 10);

  switch (preset) {
    case 'month':
      return { date_from: pad(new Date(y, m, 1)), date_to: pad(now) };
    case 'quarter': {
      const qStart = new Date(y, Math.floor(m / 3) * 3, 1);
      return { date_from: pad(qStart), date_to: pad(now) };
    }
    case 'ytd':
      return { date_from: `${y}-01-01`, date_to: pad(now) };
    case 'all':
    default:
      return {};
  }
}
