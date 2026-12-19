export const api =
  import.meta.env.VITE_API_URL?.replace(/\/$/, "") ||
  (import.meta.env.DEV ? "" : null);

export const videos = api === null ? null : api + "/api/videos";

export async function request(path, method = "GET") {
  const res = await fetch(videos + path, {
    method,
    signal: AbortSignal.timeout(15000),
    cache: "no-store",
  });
  if (res.status === 204) return;
  const data = await res.json();
  if (!res.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Request failed. Check the API.",
    );
  return data;
}

export function upload(file, rate, progress, complete, fail) {
  const xhr = new XMLHttpRequest();
  const form = new FormData();
  form.append("file", file);
  xhr.open("POST", videos + "?sample_fps=" + encodeURIComponent(rate));
  xhr.timeout = 120000;
  xhr.responseType = "json";
  xhr.upload.onprogress = (e) => {
    if (e.lengthComputable) progress(Math.floor((100 * e.loaded) / e.total));
  };
  xhr.onload = () => {
    if (xhr.status === 202 && xhr.response?.id) complete(xhr.response.id);
    else
      fail(
        typeof xhr.response?.detail === "string"
          ? xhr.response.detail
          : "Upload rejected. Check the format, rate and file size.",
      );
  };
  xhr.onerror = () =>
    fail("Cannot reach the upload service. Check the API connection.");
  xhr.ontimeout = () => fail("Upload timed out. Try a smaller file.");
  xhr.send(form);
  return xhr;
}
