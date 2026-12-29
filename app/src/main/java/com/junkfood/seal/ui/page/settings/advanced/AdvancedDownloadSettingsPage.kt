package com.junkfood.seal.ui.page.settings.advanced

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ArtTrack
import androidx.compose.material.icons.outlined.AudioFile
import androidx.compose.material.icons.outlined.Code
import androidx.compose.material.icons.outlined.Crop
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.HighQuality
import androidx.compose.material.icons.outlined.Movie
import androidx.compose.material.icons.outlined.Restore
import androidx.compose.material.icons.outlined.Sort
import androidx.compose.material.icons.outlined.Subtitles
import androidx.compose.material.icons.outlined.Sync
import androidx.compose.material.icons.outlined.Terminal
import androidx.compose.material.icons.outlined.VideoFile
import androidx.compose.material.icons.outlined.VideoSettings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.LargeTopAppBar
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.rememberTopAppBarState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.res.stringResource
import com.junkfood.seal.R
import com.junkfood.seal.ui.common.booleanState
import com.junkfood.seal.ui.common.intState
import com.junkfood.seal.ui.component.BackButton
import com.junkfood.seal.ui.component.ConfirmButton
import com.junkfood.seal.ui.component.DismissButton
import com.junkfood.seal.ui.component.PreferenceInfo
import com.junkfood.seal.ui.component.PreferenceItem
import com.junkfood.seal.ui.component.PreferenceSubtitle
import com.junkfood.seal.ui.component.PreferenceSwitch
import com.junkfood.seal.ui.component.PreferenceSwitchWithContainer
import com.junkfood.seal.ui.component.PreferenceSwitchWithDivider
import com.junkfood.seal.ui.page.settings.command.CommandTemplateDialog
import com.junkfood.seal.ui.page.settings.format.AudioConversionDialog
import com.junkfood.seal.ui.page.settings.format.AudioQuickSettingsDialog
import com.junkfood.seal.ui.page.settings.format.FormatSortingDialog
import com.junkfood.seal.ui.page.settings.format.VideoFormatDialog
import com.junkfood.seal.ui.page.settings.format.VideoQualityDialog
import com.junkfood.seal.util.AUDIO_CONVERSION_FORMAT
import com.junkfood.seal.util.AUDIO_CONVERT
import com.junkfood.seal.util.AUDIO_FORMAT
import com.junkfood.seal.util.AUDIO_QUALITY
import com.junkfood.seal.util.CROP_ARTWORK
import com.junkfood.seal.util.CUSTOM_COMMAND
import com.junkfood.seal.util.DownloadUtil
import com.junkfood.seal.util.DownloadUtil.toFormatSorter
import com.junkfood.seal.util.EMBED_METADATA
import com.junkfood.seal.util.EMBED_SUBTITLE
import com.junkfood.seal.util.FORMAT_SELECTION
import com.junkfood.seal.util.FORMAT_SORTING
import com.junkfood.seal.util.MERGE_OUTPUT_MKV
import com.junkfood.seal.util.PreferenceStrings
import com.junkfood.seal.util.PreferenceUtil
import com.junkfood.seal.util.PreferenceUtil.getBoolean
import com.junkfood.seal.util.PreferenceUtil.getInt
import com.junkfood.seal.util.PreferenceUtil.getString
import com.junkfood.seal.util.PreferenceUtil.updateBoolean
import com.junkfood.seal.util.PreferenceUtil.updateInt
import com.junkfood.seal.util.PreferenceUtil.updateString
import com.junkfood.seal.util.SORTING_FIELDS
import com.junkfood.seal.util.SUBTITLE
import com.junkfood.seal.util.TEMPLATE_ID
import com.junkfood.seal.util.USE_CUSTOM_AUDIO_PRESET
import com.junkfood.seal.util.VIDEO_FORMAT
import com.junkfood.seal.util.VIDEO_QUALITY
import kotlinx.coroutines.launch

private enum class RestoreTarget {
    VIDEO,
    AUDIO,
    ALL,
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdvancedDownloadSettingsPage(
    onNavigateBack: () -> Unit,
    onNavigateToTemplates: () -> Unit,
    onNavigateToSubtitlePage: () -> Unit,
) {
    val scrollBehavior =
        TopAppBarDefaults.exitUntilCollapsedScrollBehavior(
            rememberTopAppBarState(),
            canScroll = { true },
        )
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }
    val restoredMessage = stringResource(R.string.defaults_restored)

    // Video settings state
    var videoFormat by VIDEO_FORMAT.intState
    var videoQuality by VIDEO_QUALITY.intState
    var remuxToMkv by MERGE_OUTPUT_MKV.booleanState
    var isFormatSortingEnabled by FORMAT_SORTING.booleanState
    var sortingFields by remember { mutableStateOf(SORTING_FIELDS.getString()) }
    var isFormatSelectionEnabled by FORMAT_SELECTION.booleanState
    val downloadSubtitle by SUBTITLE.booleanState
    val embedSubtitle by EMBED_SUBTITLE.booleanState

    // Audio settings state
    var convertAudio by AUDIO_CONVERT.booleanState
    var convertFormat by AUDIO_CONVERSION_FORMAT.intState
    var audioQuality by AUDIO_QUALITY.intState
    var audioFormat by AUDIO_FORMAT.intState
    var useCustomAudioPreset by USE_CUSTOM_AUDIO_PRESET.booleanState
    var embedMetadata by EMBED_METADATA.booleanState
    var isArtworkCroppingEnabled by CROP_ARTWORK.booleanState

    // Custom command & template state
    var isCustomCommandEnabled by CUSTOM_COMMAND.booleanState
    val selectedTemplateId by TEMPLATE_ID.intState
    val templates by PreferenceUtil.templateListStateFlow.collectAsState()
    val activeTemplate =
        remember(templates, selectedTemplateId) {
            templates.find { it.id == selectedTemplateId } ?: templates.firstOrNull()
        }

    // Dialog flags
    var showVideoFormatDialog by remember { mutableStateOf(false) }
    var showVideoQualityDialog by remember { mutableStateOf(false) }
    var showFormatSorterDialog by remember { mutableStateOf(false) }
    var showAudioConvertDialog by remember { mutableStateOf(false) }
    var showAudioPresetDialog by remember { mutableStateOf(false) }
    var showEditActiveTemplateDialog by remember { mutableStateOf(false) }
    var restoreTarget by remember { mutableStateOf<RestoreTarget?>(null) }

    val refreshStateFromPreferences: () -> Unit = {
        videoFormat = VIDEO_FORMAT.getInt()
        videoQuality = VIDEO_QUALITY.getInt()
        remuxToMkv = MERGE_OUTPUT_MKV.getBoolean()
        isFormatSortingEnabled = FORMAT_SORTING.getBoolean()
        sortingFields = SORTING_FIELDS.getString()
        isFormatSelectionEnabled = FORMAT_SELECTION.getBoolean()
        convertAudio = AUDIO_CONVERT.getBoolean()
        convertFormat = AUDIO_CONVERSION_FORMAT.getInt()
        audioQuality = AUDIO_QUALITY.getInt()
        audioFormat = AUDIO_FORMAT.getInt()
        useCustomAudioPreset = USE_CUSTOM_AUDIO_PRESET.getBoolean()
        embedMetadata = EMBED_METADATA.getBoolean()
        isArtworkCroppingEnabled = CROP_ARTWORK.getBoolean()
        isCustomCommandEnabled = CUSTOM_COMMAND.getBoolean()
    }

    Scaffold(
        modifier = Modifier.fillMaxSize().nestedScroll(scrollBehavior.nestedScrollConnection),
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
        topBar = {
            LargeTopAppBar(
                title = { Text(text = stringResource(id = R.string.advanced_download_settings)) },
                navigationIcon = { BackButton(onNavigateBack) },
                scrollBehavior = scrollBehavior,
            )
        },
    ) { contentPadding ->
        LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = contentPadding) {
            item {
                PreferenceInfo(text = stringResource(R.string.advanced_download_settings_hint))
            }

            // 1. Custom yt-dlp commands & templates
            item { PreferenceSubtitle(text = stringResource(R.string.custom_command)) }
            item {
                PreferenceSwitchWithContainer(
                    title = stringResource(R.string.use_custom_command),
                    icon = Icons.Outlined.Terminal,
                    isChecked = isCustomCommandEnabled,
                    onClick = {
                        isCustomCommandEnabled = !isCustomCommandEnabled
                        CUSTOM_COMMAND.updateBoolean(isCustomCommandEnabled)
                    },
                )
            }
            item { PreferenceInfo(text = stringResource(R.string.custom_command_mode_desc)) }
            item {
                PreferenceItem(
                    title = stringResource(R.string.edit_active_command),
                    description =
                        if (activeTemplate != null) {
                            "${activeTemplate.name}: ${activeTemplate.template.replace('\n', ' ')}"
                        } else {
                            stringResource(R.string.no_active_command_template)
                        },
                    icon = Icons.Outlined.Edit,
                    enabled = activeTemplate != null,
                ) {
                    showEditActiveTemplateDialog = true
                }
            }
            item {
                PreferenceItem(
                    title = stringResource(R.string.manage_command_templates),
                    description = stringResource(R.string.custom_command_template_desc),
                    icon = Icons.Outlined.Code,
                ) {
                    onNavigateToTemplates()
                }
            }

            // 2. Video download settings
            item { PreferenceSubtitle(text = stringResource(R.string.video_download_settings)) }
            item {
                PreferenceItem(
                    title = stringResource(R.string.video_format_preference),
                    description = PreferenceStrings.getVideoFormatLabel(videoFormat),
                    icon = Icons.Outlined.VideoFile,
                    enabled = !isCustomCommandEnabled && !isFormatSortingEnabled,
                ) {
                    showVideoFormatDialog = true
                }
            }
            item {
                PreferenceItem(
                    title = stringResource(R.string.video_quality),
                    description = PreferenceStrings.getVideoResolutionDesc(videoQuality),
                    icon = Icons.Outlined.HighQuality,
                    enabled = !isCustomCommandEnabled && !isFormatSortingEnabled,
                ) {
                    showVideoQualityDialog = true
                }
            }
            item {
                PreferenceSwitch(
                    title = stringResource(R.string.remux_container_mkv),
                    description = stringResource(R.string.remux_container_mkv_desc),
                    isChecked = (downloadSubtitle && embedSubtitle) || remuxToMkv,
                    icon = Icons.Outlined.Movie,
                    enabled = !(downloadSubtitle && embedSubtitle) && !isCustomCommandEnabled,
                    onClick = {
                        remuxToMkv = !remuxToMkv
                        MERGE_OUTPUT_MKV.updateBoolean(remuxToMkv)
                    },
                )
            }
            item {
                PreferenceItem(
                    title = stringResource(R.string.subtitle),
                    description = stringResource(R.string.subtitle_desc),
                    icon = Icons.Outlined.Subtitles,
                    enabled = !isCustomCommandEnabled,
                ) {
                    onNavigateToSubtitlePage()
                }
            }
            item {
                PreferenceSwitchWithDivider(
                    title = stringResource(R.string.format_sorting),
                    icon = Icons.Outlined.Sort,
                    description = stringResource(R.string.format_sorting_desc),
                    enabled = !isCustomCommandEnabled,
                    isChecked = isFormatSortingEnabled,
                    onChecked = {
                        isFormatSortingEnabled = !isFormatSortingEnabled
                        FORMAT_SORTING.updateBoolean(isFormatSortingEnabled)
                    },
                    onClick = { showFormatSorterDialog = true },
                )
            }
            item {
                PreferenceSwitch(
                    title = stringResource(R.string.format_selection),
                    icon = Icons.Outlined.VideoSettings,
                    description = stringResource(R.string.format_selection_desc),
                    enabled = !isCustomCommandEnabled,
                    isChecked = isFormatSelectionEnabled,
                    onClick = {
                        isFormatSelectionEnabled = !isFormatSelectionEnabled
                        FORMAT_SELECTION.updateBoolean(isFormatSelectionEnabled)
                    },
                )
            }

            // 3. Audio download settings
            item { PreferenceSubtitle(text = stringResource(R.string.audio_download_settings)) }
            item {
                PreferenceItem(
                    title = stringResource(R.string.audio_quality_and_format),
                    description = stringResource(R.string.audio_quality_and_format_desc),
                    icon = Icons.Outlined.AudioFile,
                    enabled = !isCustomCommandEnabled,
                ) {
                    showAudioPresetDialog = true
                }
            }
            item {
                PreferenceSwitchWithDivider(
                    title = stringResource(R.string.convert_audio_format),
                    description = PreferenceStrings.getAudioConvertDesc(convertFormat),
                    icon = Icons.Outlined.Sync,
                    enabled = !isCustomCommandEnabled,
                    isChecked = convertAudio,
                    onChecked = {
                        convertAudio = !convertAudio
                        AUDIO_CONVERT.updateBoolean(convertAudio)
                    },
                    onClick = { showAudioConvertDialog = true },
                )
            }
            item {
                PreferenceSwitch(
                    title = stringResource(R.string.embed_metadata),
                    description = stringResource(R.string.embed_metadata_desc),
                    icon = Icons.Outlined.ArtTrack,
                    enabled = !isCustomCommandEnabled,
                    isChecked = embedMetadata,
                    onClick = {
                        embedMetadata = !embedMetadata
                        EMBED_METADATA.updateBoolean(embedMetadata)
                    },
                )
            }
            item {
                PreferenceSwitch(
                    title = stringResource(R.string.crop_artwork),
                    description = stringResource(R.string.crop_artwork_desc),
                    icon = Icons.Outlined.Crop,
                    enabled = embedMetadata && !isCustomCommandEnabled,
                    isChecked = isArtworkCroppingEnabled,
                    onClick = {
                        isArtworkCroppingEnabled = !isArtworkCroppingEnabled
                        CROP_ARTWORK.updateBoolean(isArtworkCroppingEnabled)
                    },
                )
            }

            // 4. Restore default configurations
            item { PreferenceSubtitle(text = stringResource(R.string.restore_defaults)) }
            item {
                PreferenceItem(
                    title = stringResource(R.string.restore_video_defaults),
                    description = stringResource(R.string.restore_video_defaults_desc),
                    icon = Icons.Outlined.Restore,
                ) {
                    restoreTarget = RestoreTarget.VIDEO
                }
            }
            item {
                PreferenceItem(
                    title = stringResource(R.string.restore_audio_defaults),
                    description = stringResource(R.string.restore_audio_defaults_desc),
                    icon = Icons.Outlined.Restore,
                ) {
                    restoreTarget = RestoreTarget.AUDIO
                }
            }
            item {
                PreferenceItem(
                    title = stringResource(R.string.restore_all_advanced_defaults),
                    description = stringResource(R.string.restore_all_advanced_defaults_desc),
                    icon = Icons.Outlined.Restore,
                ) {
                    restoreTarget = RestoreTarget.ALL
                }
            }
        }
    }

    if (showVideoFormatDialog) {
        VideoFormatDialog(
            videoFormatPreference = videoFormat,
            onDismissRequest = { showVideoFormatDialog = false },
        ) {
            VIDEO_FORMAT.updateInt(it)
            videoFormat = it
        }
    }

    if (showVideoQualityDialog) {
        VideoQualityDialog(
            videoQuality = videoQuality,
            onDismissRequest = { showVideoQualityDialog = false },
        ) {
            VIDEO_QUALITY.updateInt(it)
            videoQuality = it
        }
    }

    if (showFormatSorterDialog) {
        FormatSortingDialog(
            fields = sortingFields,
            onImport = {
                sortingFields =
                    DownloadUtil.DownloadPreferences.createFromPreferences().toFormatSorter()
            },
            onDismissRequest = { showFormatSorterDialog = false },
            showSwitch = false,
            onConfirm = {
                sortingFields = it
                SORTING_FIELDS.updateString(sortingFields)
            },
        )
    }

    if (showAudioConvertDialog) {
        AudioConversionDialog(
            onDismissRequest = { showAudioConvertDialog = false },
            audioFormat = convertFormat,
            onConfirm = {
                convertFormat = it
                AUDIO_CONVERSION_FORMAT.updateInt(it)
            },
        )
    }

    if (showAudioPresetDialog) {
        val currentPreferences = remember {
            DownloadUtil.DownloadPreferences.createFromPreferences()
        }
        var quality by remember { mutableIntStateOf(audioQuality) }
        var customPreset by remember { mutableStateOf(useCustomAudioPreset) }
        var conversionFmt by remember { mutableIntStateOf(convertFormat) }
        var convertEnabled by remember { mutableStateOf(convertAudio) }
        var preferredFormat by remember { mutableIntStateOf(audioFormat) }

        AudioQuickSettingsDialog(
            preferences = currentPreferences,
            audioQuality = quality,
            onQualitySelect = { quality = it },
            useCustomAudioPreset = customPreset,
            onCustomPresetToggle = { customPreset = it },
            convertAudio = convertEnabled,
            onConvertToggled = { convertEnabled = it },
            conversionFormat = conversionFmt,
            onConversionSelect = { conversionFmt = it },
            preferredFormat = preferredFormat,
            onPreferredSelect = { preferredFormat = it },
            onDismissRequest = { showAudioPresetDialog = false },
            onSave = {
                AUDIO_QUALITY.updateInt(quality)
                USE_CUSTOM_AUDIO_PRESET.updateBoolean(customPreset)
                AUDIO_CONVERSION_FORMAT.updateInt(conversionFmt)
                AUDIO_CONVERT.updateBoolean(convertEnabled)
                AUDIO_FORMAT.updateInt(preferredFormat)
                audioQuality = quality
                useCustomAudioPreset = customPreset
                convertFormat = conversionFmt
                convertAudio = convertEnabled
                audioFormat = preferredFormat
            },
        )
    }

    if (showEditActiveTemplateDialog && activeTemplate != null) {
        CommandTemplateDialog(
            commandTemplate = activeTemplate,
            newTemplate = false,
            onDismissRequest = { showEditActiveTemplateDialog = false },
        )
    }

    restoreTarget?.let { target ->
        val (titleRes, bodyRes) =
            when (target) {
                RestoreTarget.VIDEO ->
                    R.string.restore_video_defaults to R.string.restore_video_defaults_confirm
                RestoreTarget.AUDIO ->
                    R.string.restore_audio_defaults to R.string.restore_audio_defaults_confirm
                RestoreTarget.ALL ->
                    R.string.restore_all_advanced_defaults to
                        R.string.restore_all_advanced_defaults_confirm
            }
        AlertDialog(
            onDismissRequest = { restoreTarget = null },
            icon = { Icon(Icons.Outlined.Restore, contentDescription = null) },
            title = { Text(stringResource(titleRes)) },
            text = { Text(stringResource(bodyRes)) },
            dismissButton = { DismissButton { restoreTarget = null } },
            confirmButton = {
                ConfirmButton {
                    when (target) {
                        RestoreTarget.VIDEO -> PreferenceUtil.restoreVideoDefaults()
                        RestoreTarget.AUDIO -> PreferenceUtil.restoreAudioDefaults()
                        RestoreTarget.ALL -> PreferenceUtil.restoreAdvancedDownloadDefaults()
                    }
                    refreshStateFromPreferences()
                    restoreTarget = null
                    scope.launch { snackbarHostState.showSnackbar(restoredMessage) }
                }
            },
        )
    }
}
