
package com.cognicompanion.patient.ui.theme

import android.app.Activity
import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat

// -----------------------------------------------------
// DESIGN SYSTEM TOKENS (COLORS & SPACING)
// -----------------------------------------------------

object CogniColors {
    val PrimaryTeal = Color(0xFF224F5A)
    val Ivory = Color(0xFFFCF9F2)
    val SoftGreen = Color(0xFFE6F0EC)
    val LightBlue = Color(0xFFDCE8EA)
    val Warning = Color(0xFFB77935)
    val Error = Color(0xFFB84B4B)
    val TextPrimary = Color(0xFF202B2C)
    val TextSecondary = Color(0xFF465657)
    val CardSurface = Color(0xFFFFFFFF)
    val BorderSubtle = Color(0xFFD4DEDA)
}

object CogniSpacing {
    val xs = 4.dp
    val sm = 8.dp
    val md = 16.dp
    val lg = 24.dp
    val xl = 32.dp
    val minTouchTarget = 48.dp
}

private val BrandTeal = CogniColors.PrimaryTeal
private val BrandTealLight = Color(0xFFB8D4D6)
private val BrandIvory = CogniColors.Ivory

private val LightColors = lightColorScheme(
    primary = BrandTeal,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFDCEAEC),
    onPrimaryContainer = Color(0xFF153A42),

    secondary = Color(0xFF527B78),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFDCEBE5),
    onSecondaryContainer = Color(0xFF193B35),

    tertiary = Color(0xFF806044),
    onTertiary = Color.White,
    tertiaryContainer = Color(0xFFF2DFCA),
    onTertiaryContainer = Color(0xFF382512),

    background = BrandIvory,
    onBackground = Color(0xFF202B2C),

    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF202B2C),

    surfaceVariant = Color(0xFFEDF2EF),
    onSurfaceVariant = Color(0xFF465657),

    outline = Color(0xFF788889),
    outlineVariant = Color(0xFFD4DEDA),

    error = CogniColors.Error,
    onError = Color.White,
    errorContainer = Color(0xFFF9DEDC),
    onErrorContainer = Color(0xFF410E0B),

    inverseSurface = Color(0xFF303A3B),
    inverseOnSurface = Color(0xFFF0F1ED),
    inversePrimary = Color(0xFFB8D4D6),

    scrim = Color.Black
)

// -----------------------------------------------------
// DARK THEME
// -----------------------------------------------------

private val DarkColors = darkColorScheme(
    primary = Color(0xFFB8D4D6),
    onPrimary = Color(0xFF153A42),
    primaryContainer = Color(0xFF315D66),
    onPrimaryContainer = Color(0xFFDCEAEC),

    secondary = Color(0xFFA8CEC2),
    onSecondary = Color(0xFF193B35),
    secondaryContainer = Color(0xFF365D54),
    onSecondaryContainer = Color(0xFFDCEBE5),

    tertiary = Color(0xFFE3C19F),
    onTertiary = Color(0xFF382512),
    tertiaryContainer = Color(0xFF60482F),
    onTertiaryContainer = Color(0xFFF2DFCA),

    background = Color(0xFF151F20),
    onBackground = Color(0xFFE3EAE7),

    surface = Color(0xFF1D292A),
    onSurface = Color(0xFFE3EAE7),

    surfaceVariant = Color(0xFF354344),
    onSurfaceVariant = Color(0xFFC0CECA),

    outline = Color(0xFF899B98),
    outlineVariant = Color(0xFF465756),

    error = Color(0xFFFFB4AB),
    onError = Color(0xFF690005),
    errorContainer = Color(0xFF93000A),
    onErrorContainer = Color(0xFFFFDAD6),

    inverseSurface = Color(0xFFE3EAE7),
    inverseOnSurface = Color(0xFF303A3B),
    inversePrimary = BrandTeal,

    scrim = Color.Black
)

// -----------------------------------------------------
// HIGH CONTRAST THEME
// -----------------------------------------------------

private val HighContrastColors = lightColorScheme(
    primary = Color(0xFF00343D),
    onPrimary = Color.White,
    primaryContainer = Color(0xFF004D59),
    onPrimaryContainer = Color.White,

    secondary = Color(0xFF183F38),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFF28584F),
    onSecondaryContainer = Color.White,

    background = Color.White,
    onBackground = Color.Black,

    surface = Color.White,
    onSurface = Color.Black,

    surfaceVariant = Color(0xFFE8E8E8),
    onSurfaceVariant = Color.Black,

    outline = Color.Black,
    outlineVariant = Color(0xFF444444),

    error = Color(0xFF900000),
    onError = Color.White,
    errorContainer = Color(0xFF900000),
    onErrorContainer = Color.White
)

// -----------------------------------------------------
// TYPOGRAPHY
// -----------------------------------------------------

private val AppTypography = Typography().copy(
    headlineLarge = TextStyle(
        fontSize = 30.sp,
        fontWeight = FontWeight.Bold,
        lineHeight = 38.sp
    ),
    headlineMedium = TextStyle(
        fontSize = 26.sp,
        fontWeight = FontWeight.Bold,
        lineHeight = 34.sp
    ),
    titleLarge = TextStyle(
        fontSize = 22.sp,
        fontWeight = FontWeight.SemiBold,
        lineHeight = 30.sp
    ),
    titleMedium = TextStyle(
        fontSize = 18.sp,
        fontWeight = FontWeight.SemiBold,
        lineHeight = 26.sp
    ),
    bodyLarge = TextStyle(
        fontSize = 16.sp,
        fontWeight = FontWeight.Normal,
        lineHeight = 24.sp
    ),
    bodyMedium = TextStyle(
        fontSize = 14.sp,
        fontWeight = FontWeight.Normal,
        lineHeight = 21.sp
    ),
    labelLarge = TextStyle(
        fontSize = 14.sp,
        fontWeight = FontWeight.SemiBold,
        lineHeight = 20.sp
    )
)

// -----------------------------------------------------
// SHAPES
// -----------------------------------------------------

private val AppShapes = Shapes(
    extraSmall = RoundedCornerShape(8.dp),
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(22.dp),
    extraLarge = RoundedCornerShape(28.dp)
)

// -----------------------------------------------------
// MAIN THEME
// -----------------------------------------------------

@Composable
fun CogniCompanionTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = false,
    highContrast: Boolean = false,
    textScale: Float = 1.0f,
    content: @Composable () -> Unit
) {
    val context = LocalContext.current

    val useDarkColors = darkTheme && !highContrast

    val colorScheme = when {
        highContrast -> HighContrastColors

        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            if (useDarkColors) {
                dynamicDarkColorScheme(context)
            } else {
                dynamicLightColorScheme(context)
            }
        }

        useDarkColors -> DarkColors

        else -> LightColors
    }

    // System bar styling
    val view = LocalView.current

    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as? Activity)?.window

            window?.let {
                it.statusBarColor = colorScheme.background.toArgb()

                WindowCompat.getInsetsController(it, view)
                    .isAppearanceLightStatusBars = !useDarkColors
            }
        }
    }

    // Preserve system font scaling and apply optional app scaling.
    val currentDensity = LocalDensity.current

    val scaledDensity = Density(
        density = currentDensity.density,
        fontScale = currentDensity.fontScale * textScale.coerceAtLeast(0.5f)
    )

    CompositionLocalProvider(
        LocalDensity provides scaledDensity
    ) {
        MaterialTheme(
            colorScheme = colorScheme,
            typography = AppTypography,
            shapes = AppShapes,
            content = content
        )
    }
}
