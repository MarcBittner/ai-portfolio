package android.app.agent;

import android.app.agent.ScreenSnapshot;
import android.service.notification.StatusBarNotification;

/** @hide */
interface IAgentManager {
    int getState();
    ScreenSnapshot readScreen(int displayId);
    List<StatusBarNotification> listNotifications();
    void performTap(int displayId, float x, float y);
    void sendReply(String notificationKey, String text);
}
