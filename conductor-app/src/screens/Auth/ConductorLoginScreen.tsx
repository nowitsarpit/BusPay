import React, { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  Alert,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
} from "react-native";
import { useConductorAuth } from "../../context/ConductorAuthContext";
import { apiClient, setApiBaseUrl } from "../../api/client";

export const ConductorLoginScreen: React.FC = () => {
  const { login } = useConductorAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [deviceId, setDeviceId] = useState("DEV-SYNC-POS-01");
  const [apiUrl, setApiUrl] = useState(apiClient.defaults.baseURL || "");
  const [showConfig, setShowConfig] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleLogin = async () => {
    if (!email.trim() || !password.trim() || !deviceId.trim()) {
      setErrorMessage("Please enter conductor email, password, and device identifier.");
      return;
    }

    setErrorMessage(null);
    setIsLoading(true);
    try {
      await login(email.trim(), password, deviceId.trim());
    } catch (err: any) {
      const msg =
        err.response?.data?.detail ||
        err.message ||
        "Login failed. Check credentials or assigned device.";
      setErrorMessage(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSaveApiUrl = async () => {
    try {
      await setApiBaseUrl(apiUrl.trim());
      Alert.alert("Success", `API Base URL updated to: ${apiUrl.trim()}`);
      setShowConfig(false);
    } catch {
      Alert.alert("Error", "Failed to update API URL");
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <ScrollView contentContainerStyle={styles.scrollContent}>
        <View style={styles.header}>
          <View style={styles.badge}>
            <Text style={styles.badgeText}>OPERATIONAL TERMINAL</Text>
          </View>
          <Text style={styles.title}>BusPay Conductor</Text>
          <Text style={styles.subtitle}>
            Secure onboard ticket synchronization & electronic pass verification
          </Text>
        </View>

        {errorMessage && (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{errorMessage}</Text>
          </View>
        )}

        <View style={styles.formCard}>
          <Text style={styles.label}>Conductor Email</Text>
          <TextInput
            style={styles.input}
            placeholder="conductor@transit.local"
            placeholderTextColor="#64748b"
            keyboardType="email-address"
            autoCapitalize="none"
            value={email}
            onChangeText={setEmail}
            editable={!isLoading}
          />

          <Text style={styles.label}>Password</Text>
          <TextInput
            style={styles.input}
            placeholder="••••••••"
            placeholderTextColor="#64748b"
            secureTextEntry
            value={password}
            onChangeText={setPassword}
            editable={!isLoading}
          />

          <Text style={styles.label}>POS Device Identifier</Text>
          <TextInput
            style={styles.input}
            placeholder="DEV-SYNC-POS-01"
            placeholderTextColor="#64748b"
            autoCapitalize="characters"
            value={deviceId}
            onChangeText={setDeviceId}
            editable={!isLoading}
          />
          <Text style={styles.hint}>
            Must match the registered hardware device assigned to your bus.
          </Text>

          <TouchableOpacity
            style={[styles.loginButton, isLoading && styles.disabledButton]}
            onPress={handleLogin}
            disabled={isLoading}
          >
            {isLoading ? (
              <ActivityIndicator color="#ffffff" />
            ) : (
              <Text style={styles.loginButtonText}>Connect Terminal</Text>
            )}
          </TouchableOpacity>
        </View>

        <TouchableOpacity
          style={styles.configToggle}
          onPress={() => setShowConfig(!showConfig)}
        >
          <Text style={styles.configToggleText}>
            {showConfig ? "Hide Terminal Settings" : "Configure Backend URL"}
          </Text>
        </TouchableOpacity>

        {showConfig && (
          <View style={styles.configCard}>
            <Text style={styles.configLabel}>API Endpoint URL</Text>
            <TextInput
              style={styles.configInput}
              value={apiUrl}
              onChangeText={setApiUrl}
              autoCapitalize="none"
              autoCorrect={false}
            />
            <TouchableOpacity style={styles.saveButton} onPress={handleSaveApiUrl}>
              <Text style={styles.saveButtonText}>Save Endpoint</Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#090d16",
  },
  scrollContent: {
    padding: 24,
    paddingTop: 60,
    justifyContent: "center",
  },
  header: {
    alignItems: "center",
    marginBottom: 28,
  },
  badge: {
    backgroundColor: "#1e293b",
    borderColor: "#0284c7",
    borderWidth: 1,
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: 16,
    marginBottom: 12,
  },
  badgeText: {
    color: "#38bdf8",
    fontSize: 11,
    fontWeight: "700",
    letterSpacing: 1,
  },
  title: {
    fontSize: 28,
    fontWeight: "800",
    color: "#f8fafc",
    marginBottom: 8,
  },
  subtitle: {
    fontSize: 13,
    color: "#94a3b8",
    textAlign: "center",
    lineHeight: 18,
    maxWidth: 300,
  },
  errorBox: {
    backgroundColor: "#450a0a",
    borderColor: "#ef4444",
    borderWidth: 1,
    borderRadius: 8,
    padding: 12,
    marginBottom: 16,
  },
  errorText: {
    color: "#fca5a5",
    fontSize: 13,
    textAlign: "center",
  },
  formCard: {
    backgroundColor: "#111827",
    borderRadius: 16,
    padding: 20,
    borderWidth: 1,
    borderColor: "#1f2937",
    marginBottom: 16,
  },
  label: {
    color: "#cbd5e1",
    fontSize: 13,
    fontWeight: "600",
    marginBottom: 6,
    marginTop: 10,
  },
  input: {
    backgroundColor: "#1e293b",
    borderRadius: 10,
    padding: 14,
    color: "#f8fafc",
    fontSize: 15,
    borderWidth: 1,
    borderColor: "#334155",
  },
  hint: {
    color: "#64748b",
    fontSize: 11,
    marginTop: 4,
    marginBottom: 10,
  },
  loginButton: {
    backgroundColor: "#0284c7",
    borderRadius: 10,
    padding: 16,
    alignItems: "center",
    marginTop: 16,
  },
  disabledButton: {
    opacity: 0.6,
  },
  loginButtonText: {
    color: "#ffffff",
    fontSize: 16,
    fontWeight: "700",
  },
  configToggle: {
    alignItems: "center",
    padding: 12,
  },
  configToggleText: {
    color: "#0284c7",
    fontSize: 13,
    fontWeight: "600",
  },
  configCard: {
    backgroundColor: "#0f172a",
    padding: 16,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#1e293b",
    marginTop: 8,
  },
  configLabel: {
    color: "#94a3b8",
    fontSize: 12,
    marginBottom: 6,
  },
  configInput: {
    backgroundColor: "#1e293b",
    borderRadius: 8,
    padding: 10,
    color: "#f8fafc",
    fontSize: 13,
    borderWidth: 1,
    borderColor: "#334155",
    marginBottom: 10,
  },
  saveButton: {
    backgroundColor: "#334155",
    padding: 10,
    borderRadius: 8,
    alignItems: "center",
  },
  saveButtonText: {
    color: "#f8fafc",
    fontSize: 13,
    fontWeight: "600",
  },
});
