import React, { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  Alert,
} from "react-native";
import { useAuth } from "../../context/AuthContext";
import { apiClient, setApiBaseUrl } from "../../api/client";

export const LoginScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { login } = useAuth();
  const [emailOrPhone, setEmailOrPhone] = useState("");
  const [password, setPassword] = useState("");
  const [apiUrl, setApiUrl] = useState(apiClient.defaults.baseURL || "");
  const [showConfig, setShowConfig] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleLogin = async () => {
    if (!emailOrPhone.trim() || !password.trim()) {
      setErrorMessage("Please enter both email/phone and password.");
      return;
    }

    setErrorMessage(null);
    setIsLoading(true);
    try {
      await login(emailOrPhone.trim(), password);
    } catch (err: any) {
      const msg =
        err.response?.data?.detail ||
        err.message ||
        "Login failed. Please check your credentials.";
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
    } catch (e: any) {
      Alert.alert("Error", "Failed to update API URL");
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <ScrollView contentContainerStyle={styles.scrollContent}>
        {/* Brand Header */}
        <View style={styles.brandContainer}>
          <View style={styles.logoBadge}>
            <Text style={styles.logoText}>BP</Text>
          </View>
          <Text style={styles.brandTitle}>BusPay</Text>
          <Text style={styles.brandSubtitle}>Location-Aware Self-Ticketing Transit</Text>
        </View>

        {/* Card Form */}
        <View style={styles.card}>
          <Text style={styles.cardHeader}>Passenger Login</Text>

          {errorMessage && (
            <View style={styles.errorBox}>
              <Text style={styles.errorText}>{errorMessage}</Text>
            </View>
          )}

          <View style={styles.inputGroup}>
            <Text style={styles.label}>Email or Phone Number</Text>
            <TextInput
              style={styles.input}
              placeholder="e.g. passenger@buspay.local or phone"
              placeholderTextColor="#64748B"
              value={emailOrPhone}
              onChangeText={setEmailOrPhone}
              autoCapitalize="none"
              keyboardType="email-address"
            />
          </View>

          <View style={styles.inputGroup}>
            <Text style={styles.label}>Password</Text>
            <TextInput
              style={styles.input}
              placeholder="Enter your password"
              placeholderTextColor="#64748B"
              value={password}
              onChangeText={setPassword}
              secureTextEntry
            />
          </View>

          <TouchableOpacity
            style={[styles.button, isLoading && styles.buttonDisabled]}
            onPress={handleLogin}
            disabled={isLoading}
          >
            {isLoading ? (
              <ActivityIndicator color="#FFFFFF" />
            ) : (
              <Text style={styles.buttonText}>Sign In</Text>
            )}
          </TouchableOpacity>

          <View style={styles.switchRow}>
            <Text style={styles.switchText}>Don't have an account? </Text>
            <TouchableOpacity onPress={() => navigation.navigate("Register")}>
              <Text style={styles.switchLink}>Register here</Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* Development Network Config toggle */}
        <TouchableOpacity
          style={styles.configToggle}
          onPress={() => setShowConfig(!showConfig)}
        >
          <Text style={styles.configToggleText}>
            {showConfig ? "▲ Hide Connection Settings" : "⚙ Network / Server Settings"}
          </Text>
        </TouchableOpacity>

        {showConfig && (
          <View style={styles.configBox}>
            <Text style={styles.configLabel}>Backend API Base URL:</Text>
            <TextInput
              style={styles.configInput}
              value={apiUrl}
              onChangeText={setApiUrl}
              autoCapitalize="none"
              placeholder="http://10.0.2.2:8000/api/v1"
            />
            <TouchableOpacity style={styles.configButton} onPress={handleSaveApiUrl}>
              <Text style={styles.configButtonText}>Save Endpoint</Text>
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
    backgroundColor: "#090D16",
  },
  scrollContent: {
    flexGrow: 1,
    justifyContent: "center",
    padding: 24,
  },
  brandContainer: {
    alignItems: "center",
    marginBottom: 32,
  },
  logoBadge: {
    width: 64,
    height: 64,
    borderRadius: 20,
    backgroundColor: "#2563EB",
    justifyContent: "center",
    alignItems: "center",
    marginBottom: 12,
    shadowColor: "#2563EB",
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.4,
    shadowRadius: 16,
    elevation: 8,
  },
  logoText: {
    color: "#FFFFFF",
    fontSize: 28,
    fontWeight: "900",
    letterSpacing: -1,
  },
  brandTitle: {
    fontSize: 32,
    fontWeight: "800",
    color: "#F8FAFC",
    letterSpacing: -0.5,
  },
  brandSubtitle: {
    fontSize: 14,
    color: "#94A3B8",
    marginTop: 4,
  },
  card: {
    backgroundColor: "#131B2E",
    borderRadius: 24,
    padding: 24,
    borderWidth: 1,
    borderColor: "#1E293B",
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.3,
    shadowRadius: 20,
    elevation: 6,
  },
  cardHeader: {
    fontSize: 20,
    fontWeight: "700",
    color: "#F8FAFC",
    marginBottom: 20,
  },
  errorBox: {
    backgroundColor: "#450A0A",
    borderWidth: 1,
    borderColor: "#DC2626",
    borderRadius: 12,
    padding: 12,
    marginBottom: 16,
  },
  errorText: {
    color: "#FCA5A5",
    fontSize: 13,
    fontWeight: "500",
  },
  inputGroup: {
    marginBottom: 16,
  },
  label: {
    fontSize: 13,
    fontWeight: "600",
    color: "#CBD5E1",
    marginBottom: 8,
  },
  input: {
    backgroundColor: "#0B1120",
    borderWidth: 1,
    borderColor: "#334155",
    borderRadius: 14,
    paddingHorizontal: 16,
    paddingVertical: 14,
    fontSize: 15,
    color: "#F8FAFC",
  },
  button: {
    backgroundColor: "#2563EB",
    borderRadius: 14,
    paddingVertical: 16,
    alignItems: "center",
    marginTop: 8,
  },
  buttonDisabled: {
    opacity: 0.6,
  },
  buttonText: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "700",
  },
  switchRow: {
    flexDirection: "row",
    justifyContent: "center",
    marginTop: 20,
  },
  switchText: {
    color: "#94A3B8",
    fontSize: 14,
  },
  switchLink: {
    color: "#38BDF8",
    fontSize: 14,
    fontWeight: "700",
  },
  configToggle: {
    alignItems: "center",
    marginTop: 24,
    padding: 8,
  },
  configToggleText: {
    color: "#64748B",
    fontSize: 12,
    fontWeight: "600",
  },
  configBox: {
    marginTop: 8,
    backgroundColor: "#1E293B",
    borderRadius: 12,
    padding: 16,
  },
  configLabel: {
    color: "#94A3B8",
    fontSize: 12,
    marginBottom: 6,
  },
  configInput: {
    backgroundColor: "#0F172A",
    color: "#E2E8F0",
    padding: 10,
    borderRadius: 8,
    fontSize: 13,
    marginBottom: 8,
  },
  configButton: {
    backgroundColor: "#334155",
    padding: 8,
    borderRadius: 8,
    alignItems: "center",
  },
  configButtonText: {
    color: "#F8FAFC",
    fontSize: 12,
    fontWeight: "600",
  },
});
