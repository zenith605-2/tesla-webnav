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
import android.util.Base64
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.io.FileOutputStream
import java.io.FileWriter
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * 화면은 2초마다 폰에서 글자 인식(오프라인)만 하고, 글자·GPS 는 1분마다 서버(tsnavi-relay /rec)로 보낸다.
 * 이미지는 단속 관련 글자가 보일 때(2초마다)와 6초에 한 장 보냄(데이터 절약, 12/15 사용자 '양이 엄청날 것 같은데'). 폰에도 같은 것을 남김.
 */
class RecService : Service(), LocationListener {
    companion object {
        @Volatile var running = false
        @Volatile var frames = 0
        @Volatile var fixes = 0
        @Volatile var lastDir: String? = null
        const val SHOT_MS = 2000L
        const val W = 540
        const val SAMPLE_MS = 6_000L // 12/15 사용자 "한 시간 20MB 괜찮다" → 경고 없을 때도 6초마다 한 장 (약 15MB/시간)
        @Volatile var sent = 0
        @Volatile var sendErr = ""
        val KEY = Regex("단속|카메라|구간|과속|신호|버스전용|보호구역|어린이|후면|이동식")
        val LIM = Regex("^(20|30|40|50|60|70|80|90|100|110|120)$")
    }

    private var proj: MediaProjection? = null
    private var vd: VirtualDisplay? = null
    private var reader: ImageReader? = null
    private var thread: HandlerThread? = null
    private var h: Handler? = null
    private var gps: FileWriter? = null
    private var dir: File? = null
    private var wake: PowerManager.WakeLock? = null
    private var up: HandlerThread? = null
    private var uh: Handler? = null
    private val ocr by lazy { TextRecognition.getClient(KoreanTextRecognizerOptions.Builder().build()) }
    private var lastText = ""
    private var lastImg = 0L
    // 12/15 사용자 '매번 중지 눌러야 해?': 10분 동안 50m 안에 머물면(주차) 남은 것 보내고 스스로 끝냄. GPS 가 10분 안 와도(지하 주차장) 끝냄
    private var anchorLa = 0.0
    private var anchorLo = 0.0
    private var anchorT = 0L
    private var lastFixT = 0L
    private fun parkCheck() {
        if (!running) return
        val now = System.currentTimeMillis()
        if ((anchorT > 0 && now - anchorT > 10 * 60_000L) || (lastFixT > 0 && now - lastFixT > 10 * 60_000L)) { stopSelf(); return }
        h?.postDelayed(::parkCheck, 30_000)
    }
    private var sid = ""
    private var batchN = 0
    // 보낼 것 (잠금: this)
    private val qGps = JSONArray()
    private val qTxt = JSONArray()
    private val qImg = ArrayList<Pair<Long, ByteArray>>()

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
        dir = d; lastDir = name; sid = name
        gps = FileWriter(File(d, "gps.csv"), true).apply { write("t,lat,lon,acc,bearing,speed\n"); flush() }
        frames = 0; fixes = 0; sent = 0; sendErr = ""; batchN = 0; running = true
        up = HandlerThread("up").apply { start() }
        uh = Handler(up!!.looper)
        uh!!.postDelayed(::upload, 60_000)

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
        lastFixT = System.currentTimeMillis(); anchorT = 0L
        h!!.postDelayed(::parkCheck, 30_000)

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
                val now = System.currentTimeMillis()
                val lines = try {
                    Tasks.await(ocr.process(InputImage.fromBitmap(crop, 0))).textBlocks.flatMap { b ->
                        b.lines.map { l -> val r = l.boundingBox; "${l.text.trim()}@${r?.left ?: 0},${r?.top ?: 0},${r?.right ?: 0},${r?.bottom ?: 0}" }
                    }
                } catch (_: Exception) { emptyList() }
                val txt = lines.joinToString("|")
                val words = lines.map { it.substringBeforeLast('@') }
                val hit = words.any { KEY.containsMatchIn(it) || LIM.matches(it) }
                if (txt != lastText) { synchronized(this) { qTxt.put(JSONArray().put(now).put(txt)) }; lastText = txt }
                if (hit || now - lastImg >= SAMPLE_MS) {
                    lastImg = now
                    val bo = ByteArrayOutputStream(); crop.compress(Bitmap.CompressFormat.JPEG, if (hit) 60 else 45, bo)
                    val jb = bo.toByteArray()
                    FileOutputStream(File(dir, "$now${if (hit) "_k" else ""}.jpg")).use { it.write(jb) }
                    synchronized(this) { if (qImg.size < 200) qImg.add(now to jb) }
                }
                if (crop !== bmp) crop.recycle(); bmp.recycle()
                frames++
            }
        } catch (_: Exception) {}
        h?.postDelayed(::shot, SHOT_MS)
    }

    /** 1분마다 모인 글자·GPS·이미지를 보낸다. 실패하면 다음 번에 같이 (이미지는 최대 200장까지 쌓음). */
    private fun upload() {
        val body: String; val nImg: Int; val nG: Int; val nT: Int
        synchronized(this) {
            nG = qGps.length(); nT = qTxt.length(); nImg = minOf(qImg.size, 60)
            if (nG == 0 && nT == 0 && nImg == 0) { if (running) uh?.postDelayed(::upload, 60_000); return }
            val im = JSONArray(); for (k in 0 until nImg) im.put(JSONArray().put(qImg[k].first).put(Base64.encodeToString(qImg[k].second, Base64.NO_WRAP)))
            body = JSONObject().put("sid", sid).put("gps", qGps).put("txt", qTxt).put("img", im).toString()
        }
        var ok = false
        try {
            val c = URL("https://tsnavi-relay.zenithworks.workers.dev/rec?sid=$sid&n=$batchN").openConnection() as HttpURLConnection
            c.requestMethod = "POST"; c.doOutput = true; c.connectTimeout = 15000; c.readTimeout = 30000
            c.setRequestProperty("Content-Type", "application/json"); c.setRequestProperty("x-log", BuildConfig.LOG_TOKEN)
            c.outputStream.use { it.write(body.toByteArray()) }
            ok = c.responseCode == 200; if (!ok) sendErr = "서버 ${c.responseCode}"
            c.disconnect()
        } catch (e: Exception) { sendErr = e.javaClass.simpleName }
        if (ok) synchronized(this) {
            repeat(nG) { qGps.remove(0) }; repeat(nT) { qTxt.remove(0) }; repeat(nImg) { qImg.removeAt(0) }
            batchN++; sent++; sendErr = ""
        }
        if (running) uh?.postDelayed(::upload, if (ok) 60_000 else 30_000)
    }

    override fun onLocationChanged(l: Location) {
        val now = System.currentTimeMillis(); lastFixT = now
        val dd = FloatArray(1)
        if (anchorT == 0L) { anchorLa = l.latitude; anchorLo = l.longitude; anchorT = now }
        else { Location.distanceBetween(anchorLa, anchorLo, l.latitude, l.longitude, dd); if (dd[0] > 50f) { anchorLa = l.latitude; anchorLo = l.longitude; anchorT = now } }
        try {
            gps?.write("${l.time},${"%.6f".format(Locale.US, l.latitude)},${"%.6f".format(Locale.US, l.longitude)},${l.accuracy.toInt()}," +
                "${if (l.hasBearing()) l.bearing.toInt() else ""},${if (l.hasSpeed()) "%.1f".format(Locale.US, l.speed) else ""}\n")
            synchronized(this) { qGps.put(JSONArray().put(l.time).put(l.latitude).put(l.longitude).put(l.accuracy.toInt()).put(if (l.hasBearing()) l.bearing.toInt() else -1).put(if (l.hasSpeed()) l.speed.toDouble() else -1.0)) }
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
        uh?.removeCallbacksAndMessages(null)
        uh?.post { upload() } // 남은 것 마지막으로 보냄
        up?.quitSafely()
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
