package com.cognicompanion.patient

import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import com.cognicompanion.patient.reminder.ReminderScheduler
import com.cognicompanion.patient.ui.components.NotificationPermissionExplanationDialog
import com.cognicompanion.patient.ui.setup.ReminderSetupScreen
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.*
import com.cognicompanion.patient.data.remote.TokenStore
import com.cognicompanion.patient.data.repository.AuthRepository
import com.cognicompanion.patient.ui.games.GamesScreen
import com.cognicompanion.patient.ui.home.HomeScreen
import com.cognicompanion.patient.ui.login.LoginScreen
import com.cognicompanion.patient.ui.doctorconnect.DoctorConnectScreen
import com.cognicompanion.patient.ui.medications.*
import com.cognicompanion.patient.ui.memories.MemoriesScreen
import com.cognicompanion.patient.ui.profile.ProfileScreen
import com.cognicompanion.patient.ui.components.FloatingBottomNavBar
import com.cognicompanion.patient.ui.components.NavBarItem
import com.cognicompanion.patient.ui.theme.CogniCompanionTheme
import com.cognicompanion.patient.ui.today.TodayScreen
import com.cognicompanion.patient.ui.voice.VoiceAssistantScreen
import com.cognicompanion.patient.util.AppStrings
import dagger.hilt.android.AndroidEntryPoint
import kotlinx.coroutines.launch
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject lateinit var tokenStore: TokenStore
    @Inject lateinit var authRepository: AuthRepository
    @Inject lateinit var reminderScheduler: ReminderScheduler

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val textScale by tokenStore.textScaleFlow.collectAsStateWithLifecycle(initialValue = 1.0f)
            val simpleMode by tokenStore.simpleModeFlow.collectAsStateWithLifecycle(initialValue = false)
            val highContrast by tokenStore.highContrastFlow.collectAsStateWithLifecycle(initialValue = false)
            val effectiveScale = if (simpleMode) maxOf(textScale, 1.25f) else textScale

            // Notification permission handling for Android 13+ (API 33+)
            var showPermissionRationale by remember { mutableStateOf(false) }

            val permissionLauncher = rememberLauncherForActivityResult(
                contract = ActivityResultContracts.RequestPermission()
            ) { isGranted ->
                if (isGranted) {
                    // Check if exact alarms permission is needed on Android 12+
                    if (!reminderScheduler.canScheduleExactAlarms()) {
                        startActivity(reminderScheduler.createExactAlarmSettingIntent())
                    }
                }
            }

            LaunchedEffect(Unit) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    val hasNotificationPermission = ContextCompat.checkSelfPermission(
                        this@MainActivity,
                        android.Manifest.permission.POST_NOTIFICATIONS
                    ) == PackageManager.PERMISSION_GRANTED

                    if (!hasNotificationPermission) {
                        showPermissionRationale = true
                    } else if (!reminderScheduler.canScheduleExactAlarms()) {
                        startActivity(reminderScheduler.createExactAlarmSettingIntent())
                    }
                } else if (!reminderScheduler.canScheduleExactAlarms()) {
                    startActivity(reminderScheduler.createExactAlarmSettingIntent())
                }
            }

            CogniCompanionTheme(
                highContrast = highContrast,
                textScale = effectiveScale
            ) {
                CogniCompanionApp(tokenStore, authRepository, reminderScheduler)
            }
        }
    }
}

private data class NavItem(val route: String, val stringKey: String, val icon: ImageVector)

private val bottomNavItems = listOf(
    NavItem("home",     "nav_home",     Icons.Default.Home),
    NavItem("today",    "nav_today",    Icons.Default.DateRange),
    NavItem("voice",    "nav_voice",    Icons.Default.Mic),
    NavItem("games",    "nav_games",    Icons.Default.Psychology),
    NavItem("memories", "nav_memories", Icons.Default.BookmarkBorder),
    NavItem("profile",  "nav_profile",  Icons.Default.Person)
)

private val mainRoutes = bottomNavItems.map { it.route }.toSet()

@Composable
private fun CogniCompanionApp(tokenStore: TokenStore, authRepository: AuthRepository, reminderScheduler: ReminderScheduler) {
    val navController = rememberNavController()
    val scope         = rememberCoroutineScope()
    val isLoggedIn    by tokenStore.isLoggedIn().collectAsStateWithLifecycle(initialValue = null)
    val languageCode  by tokenStore.languageCodeFlow.collectAsStateWithLifecycle(initialValue = "en-IN")
    val setupDone     by tokenStore.reminderSetupDoneFlow.collectAsStateWithLifecycle(initialValue = true)

    val startDestination = when (isLoggedIn) {
        true  -> if (setupDone) "home" else "reminder_setup"
        false -> "login"
        null  -> return   // Still reading DataStore — show nothing
    }

    val currentBackStack by navController.currentBackStackEntryAsState()
    val currentRoute     = currentBackStack?.destination?.route
    val showBottomBar    = currentRoute in mainRoutes

    Scaffold(
        modifier = Modifier.fillMaxSize(),
        bottomBar = {
            if (showBottomBar) {
                FloatingBottomNavBar(
                    items = bottomNavItems.map { item ->
                        NavBarItem(
                            route = item.route,
                            label = AppStrings.get(item.stringKey, languageCode),
                            icon = item.icon
                        )
                    },
                    currentRoute = currentRoute,
                    onSelect = { item ->
                        navController.navigate(item.route) {
                            popUpTo(navController.graph.findStartDestination().id) {
                                saveState = true
                            }
                            launchSingleTop = true
                            restoreState = true
                        }
                    }
                )
            }
        }
    ) { padding ->
        NavHost(
            navController    = navController,
            startDestination = startDestination,
            modifier         = Modifier.padding(padding)
        ) {
            composable("login") {
                LoginScreen(
                    onLoginSuccess = {
                        scope.launch {
                            val done = tokenStore.isReminderSetupDone()
                            val dest = if (done) "home" else "reminder_setup"
                            navController.navigate(dest) {
                                popUpTo("login") { inclusive = true }
                            }
                        }
                    }
                )
            }
            composable("reminder_setup") {
                ReminderSetupScreen(
                    reminderScheduler = reminderScheduler,
                    onComplete = {
                        scope.launch {
                            tokenStore.saveReminderSetupDone(true)
                            navController.navigate("home") {
                                popUpTo("reminder_setup") { inclusive = true }
                            }
                        }
                    }
                )
            }
            composable("home") {
                HomeScreen(
                    onLogout = {
                        scope.launch {
                            authRepository.logout()
                            navController.navigate("login") {
                                popUpTo(0) { inclusive = true }
                            }
                        }
                    },
                    onOpenToday = { navController.navigate("today") },
                    onOpenMedications = { navController.navigate("medications") },
                    onOpenDoctorConnect = { navController.navigate("doctor_connect") }
                )
            }
            composable("doctor_connect") {
                DoctorConnectScreen(onBack = { navController.popBackStack() })
            }
            composable("medications") {
                MedicationOverviewScreen(
                    onBack = { navController.popBackStack() },
                    onOpenAdd = { navController.navigate("medications/add") },
                    onOpenHistory = { navController.navigate("medications/history") },
                    onOpenSafety = { navController.navigate("medications/safety") },
                    onOpenAdverseEvent = { navController.navigate("medications/adverse_event") }
                )
            }
            composable("medications/add") {
                AddMedicationScreen(onBack = { navController.popBackStack() })
            }
            composable("medications/history") {
                MedicationHistoryScreen(onBack = { navController.popBackStack() })
            }
            composable("medications/safety") {
                SafetyAlertsScreen(onBack = { navController.popBackStack() })
            }
            composable("medications/adverse_event") {
                AdverseEventScreen(onBack = { navController.popBackStack() })
            }
            composable("today")    { TodayScreen() }
            composable("voice")    { VoiceAssistantScreen() }
            composable("games")    { GamesScreen() }
            composable("memories") { MemoriesScreen() }
            composable("profile") {
                ProfileScreen(
                    onLoggedOut = {
                        navController.navigate("login") {
                            popUpTo(0) { inclusive = true }
                        }
                    },
                    onOpenReminderSetup = {
                        navController.navigate("reminder_setup")
                    }
                )
            }
        }
    }
}
