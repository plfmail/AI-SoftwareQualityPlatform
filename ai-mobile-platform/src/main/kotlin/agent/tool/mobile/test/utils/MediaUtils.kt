package agent.tool.mobile.test.utils

import agent.tool.mobile.test.utils.Formatter.formatToSlug
import io.github.cdimascio.dotenv.dotenv
import java.io.File
import java.util.concurrent.TimeUnit

object MediaUtils {
    val dotenv = dotenv()
    private var isRecording: Boolean = false
    private var recordingProcess: Process? = null

    private val homePath: String = dotenv["HOME_PATH"] ?: error("Home path is not set")
    private const val remoteRecordingPath = "/sdcard/video.mp4"
    private val localRecordingPath = "$homePath/video.mp4"

    private var screenshotIndex = 0

    /**
     * Takes a screenshot of the connected device.
     *
     * @param goalName The name of the goal, used to create a slug for the screenshot filename.
     * @return The path to the saved screenshot, or an error message if it failed.
     */
    fun takeScreenshot(goalName: String): String {
        screenshotIndex++
        val remoteScreenshotPath = "/sdcard/screen-$screenshotIndex.png"
        val screencapResult = AdbUtils.runAdb("shell", "screencap", "-p", remoteScreenshotPath)
        if (screencapResult.contains("Error")) return "Failed to take screenshot: $screencapResult"

        val screenshotName = "$homePath/${goalName.formatToSlug()}-$screenshotIndex.png"
        val pullResult = AdbUtils.runAdb("pull", remoteScreenshotPath, screenshotName)
        return if (pullResult.contains("Error")) "Failed to pull screenshot: $pullResult" else screenshotName
    }

    /**
     * Starts a screen recording on the connected device.
     *
     * @return A message indicating the status of the screen recording.
     */
    fun startScreenRecording(): String {
        return try {
            if (isRecording) return "Screen recording is already in progress."

            // Clean up any leftover recording from a previous run
            AdbUtils.runAdb("shell", "rm", "-f", remoteRecordingPath)

            val cmd = buildList {
                add("adb")
                AdbUtils.targetSerial?.let { add("-s"); add(it) }
                add("shell"); add("screenrecord"); add(remoteRecordingPath)
            }
            val process = ProcessBuilder(cmd)
                .redirectErrorStream(true)
                .start()
            recordingProcess = process
            isRecording = true
            "Screen recording started. Call stopScreenRecording to finish and save the video."
        } catch (e: Exception) {
            isRecording = false
            "Failed to start screen recording: ${e.message}"
        }
    }

    /**
     * Stops the current screen recording and saves the video file.
     *
     * Sends SIGINT to the device-side screenrecord process so the MP4 moov atom
     * is properly written, waits for the adb process to exit, polls the remote
     * file size until it stabilizes, then pulls and returns the local path.
     *
     * @return The path to the saved video file, or an error message if it failed.
     */
    fun stopScreenRecording(): String {
        return try {
            if (!isRecording || recordingProcess == null) return "No screen recording in progress."

            // 1. Signal device-side screenrecord to finalize the MP4
            val sigResult = AdbUtils.runAdb("shell", "pkill", "-SIGINT", "screenrecord")
            if (sigResult.contains("Error", ignoreCase = true)) {
                // pkill may not be available on all devices; fall back to destroy
                recordingProcess?.destroy()
            }

            // 2. Wait for local adb process to exit cleanly
            val proc = recordingProcess!!
            if (!proc.waitFor(10, TimeUnit.SECONDS)) {
                proc.destroy()
                proc.waitFor(2, TimeUnit.SECONDS)
            }
            recordingProcess = null
            isRecording = false

            // 3. Wait for remote file size to stabilize (device flush)
            waitForRemoteFileStable(remoteRecordingPath)

            // 4. Pull the video
            val pullResult = AdbUtils.runAdb("pull", remoteRecordingPath, localRecordingPath)

            // 5. Clean up device-side file
            AdbUtils.runAdb("shell", "rm", "-f", remoteRecordingPath)

            if (pullResult.contains("Error", ignoreCase = true)) {
                "Failed to pull video: $pullResult"
            } else if (!File(localRecordingPath).exists() || File(localRecordingPath).length() == 0L) {
                "Failed to save video: file missing or empty"
            } else {
                localRecordingPath
            }
        } catch (e: Exception) {
            isRecording = false
            recordingProcess = null
            "Failed to stop screen recording: ${e.message}"
        }
    }

    /**
     * Polls the remote file size until it stops growing, indicating the device
     * has finished writing it. Gives up after ~3 seconds.
     */
    private fun waitForRemoteFileStable(remotePath: String) {
        var lastSize = -1L
        repeat(10) {
            val sizeStr = AdbUtils.runAdb("shell", "stat", "-c", "%s", remotePath).trim()
            val size = sizeStr.toLongOrNull()
            if (size != null && size > 0 && size == lastSize) return
            if (size != null) lastSize = size
            try { Thread.sleep(300) } catch (_: InterruptedException) { return }
        }
    }
}
