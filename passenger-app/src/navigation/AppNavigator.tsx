import React from "react";
import { View, ActivityIndicator, StyleSheet } from "react-native";
import { NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";

import { useAuth } from "../context/AuthContext";
import { LoginScreen } from "../screens/Auth/LoginScreen";
import { RegisterScreen } from "../screens/Auth/RegisterScreen";
import { QRScannerScreen } from "../screens/Scan/QRScannerScreen";
import { TripContextScreen } from "../screens/Booking/TripContextScreen";
import { DestinationScreen } from "../screens/Booking/DestinationScreen";
import { PaymentScreen } from "../screens/Booking/PaymentScreen";
import { TicketScreen } from "../screens/Ticket/TicketScreen";
import { TicketHistoryScreen } from "../screens/Ticket/TicketHistoryScreen";
import { ProfileScreen } from "../screens/Profile/ProfileScreen";

const Stack = createNativeStackNavigator();
const Tab = createBottomTabNavigator();

const MainTabNavigator = () => {
  return (
    <Tab.Navigator
      screenOptions={{
        headerStyle: { backgroundColor: "#090D16" },
        headerTintColor: "#F8FAFC",
        headerTitleStyle: { fontWeight: "800" },
        tabBarStyle: {
          backgroundColor: "#0F172A",
          borderTopColor: "#1E293B",
          paddingBottom: 6,
          paddingTop: 6,
          height: 60,
        },
        tabBarActiveTintColor: "#38BDF8",
        tabBarInactiveTintColor: "#64748B",
        tabBarLabelStyle: { fontSize: 11, fontWeight: "700" },
      }}
    >
      <Tab.Screen
        name="ScanQR"
        component={QRScannerScreen}
        options={{ title: "Scan Bus QR", tabBarLabel: "Scan & Book" }}
      />
      <Tab.Screen
        name="MyTickets"
        component={TicketHistoryScreen}
        options={{ title: "My Tickets", tabBarLabel: "My Tickets" }}
      />
      <Tab.Screen
        name="Profile"
        component={ProfileScreen}
        options={{ title: "Profile", tabBarLabel: "Profile" }}
      />
    </Tab.Navigator>
  );
};

export const AppNavigator: React.FC = () => {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <View style={styles.splash}>
        <ActivityIndicator size="large" color="#2563EB" />
      </View>
    );
  }

  return (
    <NavigationContainer>
      <Stack.Navigator
        screenOptions={{
          headerStyle: { backgroundColor: "#090D16" },
          headerTintColor: "#F8FAFC",
          headerTitleStyle: { fontWeight: "800" },
          contentStyle: { backgroundColor: "#090D16" },
        }}
      >
        {!user ? (
          // Auth Stack
          <>
            <Stack.Screen
              name="Login"
              component={LoginScreen}
              options={{ headerShown: false }}
            />
            <Stack.Screen
              name="Register"
              component={RegisterScreen}
              options={{ headerShown: false }}
            />
          </>
        ) : (
          // Authenticated App Stack
          <>
            <Stack.Screen
              name="MainTabs"
              component={MainTabNavigator}
              options={{ headerShown: false }}
            />
            <Stack.Screen
              name="TripContext"
              component={TripContextScreen}
              options={{ title: "Active Transit Context" }}
            />
            <Stack.Screen
              name="Destination"
              component={DestinationScreen}
              options={{ title: "Select Destination" }}
            />
            <Stack.Screen
              name="Payment"
              component={PaymentScreen}
              options={{ title: "Checkout" }}
            />
            <Stack.Screen
              name="TicketView"
              component={TicketScreen}
              options={{ title: "Electronic Ticket", headerBackVisible: false }}
            />
          </>
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
};

const styles = StyleSheet.create({
  splash: {
    flex: 1,
    backgroundColor: "#090D16",
    justifyContent: "center",
    alignItems: "center",
  },
});
