const API_URL = process.env.EXPO_PUBLIC_API_URL || "http://localhost:8000";

export async function uploadWastePhoto(uri) {
  const form = new FormData();
  form.append("file", { uri, name: "citizen_scan.jpg", type: "image/jpeg" });
  const res = await fetch(`${API_URL}/api/detection/image?source=mobile`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error(`Detection failed (${res.status})`);
  return res.json();
}

export async function fetchRecyclingCenters() {
  const res = await fetch(`${API_URL}/api/recycling-centers`);
  if (!res.ok) throw new Error("Could not load centers");
  return res.json();
}

export async function submitCitizenReport(payload) {
  const res = await fetch(`${API_URL}/api/citizen/reports`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...payload, mask_location: true }),
  });
  if (!res.ok) throw new Error("Report submission failed");
  return res.json();
}
