// Keep the clip until its server receipt is durable. A lost reply reuses the same key.
export type ClipSlot =
  | { scope: string; key: string; audio: Blob; recordingId?: undefined }
  | { scope: string; key: string; audio?: undefined; recordingId: string };

let opening: Promise<IDBDatabase> | undefined;
function database() {
  if (!opening) {
    opening = new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open("ordersir-capture", 1);
      request.onupgradeneeded = () => request.result.createObjectStore("clips", { keyPath: "scope" });
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    }).catch((error) => { opening = undefined; throw error; });
  }
  return opening;
}

export async function readSlot(scope: string): Promise<ClipSlot | undefined> {
  const db = await database();
  return new Promise((resolve, reject) => {
    const request = db.transaction("clips").objectStore("clips").get(scope);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

export async function changeSlot(scope: string, next?: ClipSlot, expectedKey?: string) {
  const db = await database();
  return new Promise<void>((resolve, reject) => {
    const tx = db.transaction("clips", "readwrite");
    const store = tx.objectStore("clips");
    const read = store.get(scope);
    read.onsuccess = () => {
      // A second tab can resume the same clip. It must never overwrite a newer one.
      if (read.result?.key !== expectedKey) { tx.abort(); return; }
      if (next) store.put(next);
      else store.delete(scope);
    };
    tx.oncomplete = () => resolve();
    tx.onabort = () => reject(tx.error ?? new Error("This table’s recording changed in another tab. Reload the table."));
  });
}

export function uploadKey() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, "0")).join("");
}
