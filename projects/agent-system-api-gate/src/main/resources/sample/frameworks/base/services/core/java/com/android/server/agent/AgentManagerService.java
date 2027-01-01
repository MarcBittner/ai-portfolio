package com.android.server.agent;

import static android.Manifest.permission.PERFORM_AGENT_ACTIONS;
import static android.Manifest.permission.READ_AGENT_CONTEXT;
import static android.Manifest.permission.READ_AGENT_STATE;

import android.app.agent.IAgentManager;
import android.app.agent.ScreenSnapshot;
import android.content.Context;
import android.os.Binder;
import android.service.notification.StatusBarNotification;

import com.android.server.SystemService;

import java.util.List;

/** Lets the on-device agent see and act in other apps. Runs inside system_server. */
public final class AgentManagerService extends SystemService {
    private final Context mContext;
    private final AgentInputInjector mInjector;
    private final AgentScreenReader mScreenReader;
    private final AgentNotifications mNotifications;
    private final AgentConfirmation mConfirmation;
    private volatile int mState;

    public AgentManagerService(Context context) {
        super(context);
        mContext = context;
        mInjector = new AgentInputInjector(context);
        mScreenReader = new AgentScreenReader(context);
        mNotifications = new AgentNotifications(context);
        mConfirmation = new AgentConfirmation(context);
    }

    @Override
    public void onStart() {
        publishBinderService("agent", new BinderService());
    }

    private final class BinderService extends IAgentManager.Stub {
        @Override
        public int getState() {
            mContext.enforceCallingOrSelfPermission(READ_AGENT_STATE, "getState");
            return mState;
        }

        @Override
        public ScreenSnapshot readScreen(int displayId) {
            mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, "readScreen");
            final long token = Binder.clearCallingIdentity();
            try {
                return mScreenReader.capture(displayId);
            } finally {
                Binder.restoreCallingIdentity(token);
            }
        }

        @Override
        public List<StatusBarNotification> listNotifications() {
            mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, "listNotifications");
            final long token = Binder.clearCallingIdentity();
            try {
                return mNotifications.active();
            } finally {
                Binder.restoreCallingIdentity(token);
            }
        }

        @Override
        public void performTap(int displayId, float x, float y) {
            final long token = Binder.clearCallingIdentity();
            try {
                mContext.enforceCallingOrSelfPermission(PERFORM_AGENT_ACTIONS, "performTap");
                requireUserConfirmed("performTap");
                mInjector.tap(displayId, x, y);
            } finally {
                Binder.restoreCallingIdentity(token);
            }
        }

        @Override
        public void sendReply(String notificationKey, String text) {
            mContext.enforceCallingOrSelfPermission(PERFORM_AGENT_ACTIONS, "sendReply");
            final long token = Binder.clearCallingIdentity();
            try {
                mNotifications.reply(notificationKey, text);
            } finally {
                Binder.restoreCallingIdentity(token);
            }
        }

        /** Throws unless the person just approved this action on the phone itself. */
        private void requireUserConfirmed(String action) {
            if (!mConfirmation.approvedOnDevice(action)) {
                throw new SecurityException(action + " was not approved by the user");
            }
        }
    }
}
