package app.zenith.navrec

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/**
 * 네이버지도를 켜 둔 채 주행할 때 화면(2초마다 1장)과 GPS(1초마다)를 기록한다.
 * 기록은 Android/data/app.zenith.navrec/files/rec/<시작시각>/ 에 남고, 맥에서 adb pull 로 가져가 TS내비 주행 기록과 비교한다.
 * 의심 지점 찾기용(우리 코드·공공데이터 점검)이며 화면에서 읽은 카메라 정보를 공개 데이터에 그대로 넣지 않는다.
 */
class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var btn: Button
    private val ui = Handler(Looper.getMainLooper())

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        status = TextView(this).apply { textSize = 18f; gravity = Gravity.CENTER; setPadding(40, 40, 40, 40) }
        btn = Button(this).apply { textSize = 22f; setOnClickListener { toggle() } }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER
            addView(status); addView(btn)
        })
        val need = mutableListOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)
        if (Build.VERSION.SDK_INT >= 33) need += Manifest.permission.POST_NOTIFICATIONS
        val miss = need.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (miss.isNotEmpty()) requestPermissions(miss.toTypedArray(), 1)
        refresh()
    }

    private fun refresh() {
        val on = RecService.running
        btn.text = if (on) "기록 끝내기" else "기록 시작"
        status.text = if (on) "기록 중\n화면 ${RecService.frames}장 · GPS ${RecService.fixes}개\n서버 전송 ${RecService.sent}번" + (if (RecService.sendErr.isNotEmpty()) " (실패: ${RecService.sendErr})" else "") + "\n\n네이버지도로 돌아가 안내를 켜세요\n10분 동안 서 있으면 저절로 끝납니다" else
            "네이버지도와 함께 켜 두면\n화면 글자와 GPS 를 1분마다 서버로 보냅니다\n\n시작 후 '전체 화면'을 고르세요" + (RecService.lastDir?.let { "\n\n마지막 기록: $it" } ?: "")
        ui.removeCallbacksAndMessages(null)
        ui.postDelayed({ refresh() }, 1000)
    }

    private fun toggle() {
        if (RecService.running) {
            stopService(Intent(this, RecService::class.java)); refresh(); return
        }
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION), 1); return
        }
        val mpm = getSystemService(MediaProjectionManager::class.java)
        startActivityForResult(mpm.createScreenCaptureIntent(), 7)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != 7 || resultCode != RESULT_OK || data == null) return
        val i = Intent(this, RecService::class.java).putExtra("code", resultCode).putExtra("data", data)
        startForegroundService(i)
        refresh()
    }

    override fun onDestroy() { ui.removeCallbacksAndMessages(null); super.onDestroy() }
}
