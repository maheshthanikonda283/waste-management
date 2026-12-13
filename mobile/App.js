import React, { useEffect, useState } from "react";
import { SafeAreaView, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View, Alert } from "react-native";
import * as ImagePicker from "expo-image-picker";
import { STRINGS } from "./src/i18n/strings";
import { fetchRecyclingCenters, submitCitizenReport, uploadWastePhoto } from "./src/services/mobileApi";

export default function App() {
  const [lang, setLang] = useState("en");
  const [tab, setTab] = useState("scan");
  const [scanResult, setScanResult] = useState(null);
  const [centers, setCenters] = useState([]);
  const [reportDesc, setReportDesc] = useState("");
  const [reportType, setReportType] = useState("overflowing_bin");
  const [points, setPoints] = useState(315);

  const t = STRINGS[lang];

  useEffect(() => {
    fetchRecyclingCenters().then((d) => setCenters(d.centers || [])).catch(() => {});
  }, []);

  const handleScan = async () => {
    const perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) {
      Alert.alert("Permission required", "Camera permission is needed to scan waste.");
      return;
    }
    const pick = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.7 });
    if (pick.canceled || !pick.assets?.[0]?.uri) return;
    try {
      const res = await uploadWastePhoto(pick.assets[0].uri);
      setScanResult(res);
      setPoints((p) => p + 5);
    } catch (e) {
      Alert.alert("Scan error", e.message);
    }
  };

  const handleReport = async () => {
    if (!reportDesc.trim()) return;
    try {
      const res = await submitCitizenReport({
        report_type: reportType,
        description: reportDesc,
        latitude: 17.442,
        longitude: 78.389,
      });
      Alert.alert("Submitted", `Report ${res.report_code} logged with location privacy masking.`);
      setReportDesc("");
      setPoints((p) => p + 15);
    } catch (e) {
      Alert.alert("Error", e.message);
    }
  };

  return (
    <SafeAreaView style={styles.root}>
      <View style={styles.header}>
        <Text style={styles.title}>{t.appName}</Text>
        <View style={styles.langRow}>
          {["en", "hi", "te"].map((code) => (
            <TouchableOpacity key={code} onPress={() => setLang(code)} style={[styles.langBtn, lang === code && styles.langActive]}>
              <Text style={styles.langText}>{code.toUpperCase()}</Text>
            </TouchableOpacity>
          ))}
        </View>
      </View>

      <ScrollView contentContainerStyle={styles.body}>
        {tab === "scan" && (
          <View style={styles.card}>
            <TouchableOpacity onPress={handleScan} style={styles.primaryBtn}>
              <Text style={styles.primaryBtnText}>{t.pickImage}</Text>
            </TouchableOpacity>
            {scanResult && (
              <View style={styles.resultBox}>
                <Text style={styles.resultTitle}>
                  {scanResult.predicted_category.toUpperCase()} ({(scanResult.confidence * 100).toFixed(1)}%)
                </Text>
                <Text style={styles.subText}>Bin: {scanResult.guidance?.bin_color}</Text>
                <Text style={styles.subText}>{scanResult.guidance?.disposal_guidance}</Text>
                <Text style={styles.warnText}>{scanResult.advisory_message}</Text>
              </View>
            )}
          </View>
        )}

        {tab === "centers" && (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>{t.nearbyTitle}</Text>
            {centers.map((c) => (
              <View key={c.id} style={styles.listItem}>
                <Text style={styles.itemTitle}>{c.name}</Text>
                <Text style={styles.subText}>{c.center_type} • {c.operating_hours}</Text>
                <Text style={styles.subText}>{c.address}</Text>
              </View>
            ))}
          </View>
        )}

        {tab === "report" && (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>{t.report}</Text>
            <View style={styles.langRow}>
              {["overflowing_bin", "illegal_dumping", "collection_request"].map((rt) => (
                <TouchableOpacity key={rt} onPress={() => setReportType(rt)} style={[styles.chip, reportType === rt && styles.chipActive]}>
                  <Text style={styles.chipText}>{rt.replace("_", " ")}</Text>
                </TouchableOpacity>
              ))}
            </View>
            <TextInput
              value={reportDesc}
              onChangeText={setReportDesc}
              placeholder="Describe the issue..."
              placeholderTextColor="#64748b"
              multiline
              style={styles.input}
            />
            <Text style={styles.warnText}>{t.privacyNote}</Text>
            <TouchableOpacity onPress={handleReport} style={styles.primaryBtn}>
              <Text style={styles.primaryBtnText}>{t.submitReport}</Text>
            </TouchableOpacity>
          </View>
        )}

        {tab === "profile" && (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>{t.points}</Text>
            <Text style={styles.pointsText}>{points} pts</Text>
            <Text style={styles.subText}>Demo citizen profile — rewards tracking for proper waste segregation and verified reports.</Text>
          </View>
        )}
      </ScrollView>

      <View style={styles.tabBar}>
        {[
          { id: "scan", label: t.scan },
          { id: "centers", label: t.centers },
          { id: "report", label: t.report },
          { id: "profile", label: t.profile },
        ].map((item) => (
          <TouchableOpacity key={item.id} onPress={() => setTab(item.id)} style={styles.tabItem}>
            <Text style={[styles.tabText, tab === item.id && styles.tabActive]}>{item.label}</Text>
          </TouchableOpacity>
        ))}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#020617" },
  header: { padding: 16, flexDirection: "row", justifyContent: "space-between", alignItems: "center", borderBottomWidth: 1, borderColor: "#1e293b" },
  title: { color: "#10b981", fontSize: 18, fontWeight: "700" },
  langRow: { flexDirection: "row", gap: 6, flexWrap: "wrap" },
  langBtn: { paddingHorizontal: 8, paddingVertical: 4, borderRadius: 6, borderWidth: 1, borderColor: "#334155" },
  langActive: { backgroundColor: "#059669", borderColor: "#059669" },
  langText: { color: "#fff", fontSize: 11, fontWeight: "600" },
  body: { padding: 16, gap: 12 },
  card: { backgroundColor: "#0f172a", borderRadius: 12, padding: 16, borderWidth: 1, borderColor: "#1e293b", gap: 12 },
  primaryBtn: { backgroundColor: "#059669", borderRadius: 10, padding: 14, alignItems: "center" },
  primaryBtnText: { color: "#fff", fontWeight: "700" },
  resultBox: { backgroundColor: "#020617", borderRadius: 8, padding: 12, gap: 4 },
  resultTitle: { color: "#34d399", fontWeight: "700", fontSize: 15 },
  sectionTitle: { color: "#f8fafc", fontWeight: "700", fontSize: 16 },
  itemTitle: { color: "#e2e8f0", fontWeight: "600", fontSize: 14 },
  subText: { color: "#94a3b8", fontSize: 12 },
  warnText: { color: "#fbbf24", fontSize: 11 },
  listItem: { borderBottomWidth: 1, borderColor: "#1e293b", paddingBottom: 10, gap: 2 },
  input: { backgroundColor: "#020617", color: "#fff", borderRadius: 8, borderWidth: 1, borderColor: "#334155", padding: 12, minHeight: 90 },
  chip: { paddingHorizontal: 10, paddingVertical: 6, borderRadius: 8, borderWidth: 1, borderColor: "#334155" },
  chipActive: { backgroundColor: "#0284c7", borderColor: "#0284c7" },
  chipText: { color: "#e2e8f0", fontSize: 11, textTransform: "capitalize" },
  pointsText: { color: "#10b981", fontSize: 32, fontWeight: "800" },
  tabBar: { flexDirection: "row", borderTopWidth: 1, borderColor: "#1e293b", backgroundColor: "#0f172a" },
  tabItem: { flex: 1, paddingVertical: 14, alignItems: "center" },
  tabText: { color: "#94a3b8", fontSize: 12, fontWeight: "600" },
  tabActive: { color: "#10b981" },
});
