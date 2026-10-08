import React from "react";
import { NavigationContainer } from "@react-navigation/native";
import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { Text, View, StyleSheet, ActivityIndicator } from "react-native";

import { useConductorAuth } from "../context/ConductorAuthContext";
import { ConductorLoginScreen } from "../screens/Auth/ConductorLoginScreen";
import { TripOverviewScreen } from "../screens/Dashboard/TripOverviewScreen";
import { LiveTicketsScreen } from "../screens/Tickets/LiveTicketsScreen";
import { TicketVerificationScreen } from "../screens/Verification/TicketVerificationScreen";
import { OnboardPassengersScreen } from "../screens/Passengers/OnboardPassengersScreen";
import { TerminalSettingsScreen } from "../screens/Settings/TerminalSettingsScreen";

const Tab = createBottomTabNavigator();
const Stack = createNativeStackNavigator();

const TabBarIcon = ({ label, focused }: { label: string; focused: boolean }) => {
  const getIcon = () => {
    switch (label) {
      case "Overview":
        return "🚌";
      case "Live Feed":
        return "📋";
      case "Verify Pass":
        return "🔍";
      case "Onboard":
        return "👥";
      case "Terminal":
        return "⚙️";
      default:
        return "•";
    }
  };

  return (
    <View style={styles.iconContainer}>
      <Text style={[styles.tabEmoji, focused && styles.tabEmojiFocused]}>{getIcon()}</Text>
    </View>
  );
};

const MainTabNavigator = () => {
  return (
    <Tab.Navigator
      screenOptions={{
        headerShown: false,
        tabBarStyle: {
          backgroundColor: "#0b0f19",
          borderTopColor: "#1e293b",
          borderTopWidth: 1,
          height: 64,
          paddingBottom: 8,
          paddingTop: 8,
        },
        tabBarActiveTintColor: "#38bdf8",
        tabBarInactiveTintColor: "#64748b",
        tabBarLabelStyle: {
          fontSize: 11,
          fontWeight: "700",
        },
      }}
    >
      <Tab.Screen
        name="Overview"
        component={TripOverviewScreen}
        options={{
          tabBarLabel: "Overview",
          tabBarIcon: ({ focused }) => <TabBarIcon label="Overview" focused={focused} />,
        }}
      />
      <Tab.Screen
        name="LiveTickets"
        component={LiveTicketsScreen}
        options={{
          tabBarLabel: "Live Feed",
          tabBarIcon: ({ focused }) => <TabBarIcon label="Live Feed" focused={focused} />,
        }}
      />
      <Tab.Screen
        name="VerifyPass"
        component={TicketVerificationScreen}
        options={{
          tabBarLabel: "Verify Pass",
          tabBarIcon: ({ focused }) => <TabBarIcon label="Verify Pass" focused={focused} />,
        }}
      />
      <Tab.Screen
        name="Onboard"
        component={OnboardPassengersScreen}
        options={{
          tabBarLabel: "Onboard",
          tabBarIcon: ({ focused }) => <TabBarIcon label="Onboard" focused={focused} />,
        }}
      />
      <Tab.Screen
        name="Settings"
        component={TerminalSettingsScreen}
        options={{
          tabBarLabel: "Terminal",
          tabBarIcon: ({ focused }) => <TabBarIcon label="Terminal" focused={focused} />,
        }}
      />
    </Tab.Navigator>
  );
};

export const ConductorNavigator: React.FC = () => {
  const { user, accessToken, isLoading } = useConductorAuth();

  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#0284c7" />
        <Text style={styles.loadingText}>Initializing Conductor Terminal...</Text>
      </View>
    );
  }

  return (
    <NavigationContainer>
      <Stack.Navigator screenOptions={{ headerShown: false }}>
        {!accessToken || !user ? (
          <Stack.Screen name="Login" component={ConductorLoginScreen} />
        ) : (
          <Stack.Screen name="MainTabs" component={MainTabNavigator} />
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
};

const styles = StyleSheet.create({
  loadingContainer: {
    flex: 1,
    backgroundColor: "#090d16",
    justifyContent: "center",
    alignItems: "center",
  },
  loadingText: {
    marginTop: 12,
    color: "#94a3b8",
    fontSize: 14,
    fontWeight: "600",
  },
  iconContainer: {
    alignItems: "center",
    justifyContent: "center",
  },
  tabEmoji: {
    fontSize: 18,
    opacity: 0.6,
  },
  tabEmojiFocused: {
    opacity: 1,
  },
});
