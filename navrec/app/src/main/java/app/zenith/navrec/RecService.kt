package app.zenith.navrec

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.os.PowerManager
import java.io.File
import java.io.FileOutputStream
import java.io.FileWriter
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** 화면 2초마다 JPEG 1장(폭 540), GPS 1초마다 gps.csv 한 줄. */
class RecService : Service(), LocationListener {
    companion object {
        @Volatile var running = false
        @Volatile var frames = 0
        @Volatile var fixes = 0
        @Volatile var lastDir: String? = null
        const val SHOT_MS = 2000L
        const val W = 540
    }

    private var proj: MediaProjection? = null
    private var vd: VirtualDisplay? = null
    private var reader: ImageReader? = null
    private var thread: HandlerThread? = null
    private var h: Handler? = null
    private var gps: FileWriter? = null
    private var dir: File? = null
    private var wake: PowerManager.WakeLock? = null

    override fun onBind(intent: Intent?): IBinder? = null

    @SuppressLint("MissingPermission")
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (running || intent == null) return START_NOT_STICKY
        startFg()
        val code = intent.getIntExtra("code", 0)
        @Suppress("DEPRECATION") val data: Intent = intent.getParcelableExtra("data") ?: run { stopSelf(); return START_NOT_STICKY }
        val mpm = getSystemService(MediaProjectionManager::class.java)
        val p = mpm.getMediaProjection(code, data) ?: run { stopSelf(); return START_NOT_STICKY }
        proj = p

        val name = SimpleDateFormat("yyyy-MM-dd_HHmmss", Locale.KOREA).format(Date())
        val d = File(getExternalFilesDir(null), "rec/$name").apply { mkdirs() }
        dir = d; lastDir = name
        gps = FileWriter(File(d, "gps.csv"), true).apply { write("t,lat,lon,acc,bearing,speed\n"); flush() }
        frames = 0; fixes = 0; running = true

        thread = HandlerThread("rec").apply { start() }
        h = Handler(thread!!.looper)
        p.registerCallback(object : MediaProjection.Callback() {
            override fun onStop() { stopSelf() } // 사용자가 알림·상태 표시줄에서 공유를 멈춤
        }, h)

        val dm = resources.displayMetrics
        val hgt = (dm.heightPixels.toLong() * W / dm.widthPixels).toInt().coerceAtLeast(100)
        val r = ImageReader.newInstance(W, hgt, PixelFormat.RGBA_8888, 2)
        reader = r
        vd = p.createVirtualDisplay("navrec", W, hgt, dm.densityDpi * W / dm.widthPixels,
            DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, r.surface, null, h)
        h!!.postDelayed(::shot, 1500)

        val lm = getSystemService(LocationManager::class.java)
        lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1000L, 0f, this, thread!!.looper)
        wake = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "navrec:rec").apply { acquire(4 * 3600_000L) }
        return START_NOT_STICKY
    }

    private fun shot() {
        if (!running) return
        try {
            reader?.acquireLatestImage()?.use { img ->
                val pl = img.planes[0]
                val rowPx = pl.rowStride / pl.pixelStride
                val bmp = Bitmap.createBitmap(rowPx, img.height, Bitmap.Config.ARGB_8888)
                bmp.copyPixelsFromBuffer(pl.buffer)
                val crop = if (rowPx != img.width) Bitmap.createBitmap(bmp, 0, 0, img.width, img.height) else bmp
                FileOutputStream(File(dir, "${System.currentTimeMillis()}.jpg")).use { crop.compress(Bitmap.CompressFormat.JPEG, 60, it) }
                if (crop !== bmp) crop.recycle(); bmp.recycle()
                frames++
            }
        } catch (_: Exception) {}
        h?.postDelayed(::shot, SHOT_MS)
    }

    override fun onLocationChanged(l: Location) {
        try {
            gps?.write("${l.time},${"%.6f".format(Locale.US, l.latitude)},${"%.6f".format(Locale.US, l.longitude)},${l.accuracy.toInt()}," +
                "${if (l.hasBearing()) l.bearing.toInt() else ""},${if (l.hasSpeed()) "%.1f".format(Locale.US, l.speed) else ""}\n")
            fixes++
            if (fixes % 10 == 0) gps?.flush()
        } catch (_: Exception) {}
    }

    private fun startFg() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel("rec", "주행 기록", NotificationManager.IMPORTANCE_LOW))
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val n = Notification.Builder(this, "rec").setContentTitle("주행 기록 중").setContentText("화면 2초·GPS 1초")
            .setSmallIcon(android.R.drawable.ic_menu_camera).setOngoing(true).setContentIntent(open).build()
        if (Build.VERSION.SDK_INT >= 29)
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION or ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
        else startForeground(1, n)
    }

    override fun onDestroy() {
        running = false
        try { getSystemService(LocationManager::class.java).removeUpdates(this) } catch (_: Exception) {}
        h?.removeCallbacksAndMessages(null)
        try { vd?.release() } catch (_: Exception) {}
        try { reader?.close() } catch (_: Exception) {}
        try { proj?.stop() } catch (_: Exception) {}
        try { gps?.flush(); gps?.close() } catch (_: Exception) {}
        thread?.quitSafely()
        try { wake?.release() } catch (_: Exception) {}
        super.onDestroy()
    }
}
