import React from "react";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { ConductorAuthProvider } from "./src/context/ConductorAuthContext";
import { ConductorNavigator } from "./src/navigation/ConductorNavigator";

export default function App() {
  return (
    <SafeAreaProvider>
      <ConductorAuthProvider>
        <StatusBar style="light" backgroundColor="#090d16" />
        <ConductorNavigator />
      </ConductorAuthProvider>
    </SafeAreaProvider>
  );
}
