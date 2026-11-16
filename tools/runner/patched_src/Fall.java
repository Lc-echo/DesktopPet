package com.group_finity.mascot.action;

import com.group_finity.mascot.Main;
import com.group_finity.mascot.Mascot;
import com.group_finity.mascot.animation.Animation;
import com.group_finity.mascot.environment.Area;
import com.group_finity.mascot.environment.MascotEnvironment;
import com.group_finity.mascot.script.VariableException;
import com.group_finity.mascot.script.VariableMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.awt.Point;
import java.util.List;
import java.util.ResourceBundle;

/**
 * Patched copy of Fall from DesktopPet.jar (2026-11-16):
 * physics is kept byte-for-byte equivalent, with one added hard bottom clamp so a
 * non-dragged fall can never push the anchor past the screen bottom even if the
 * floor probe misses (prevents fully leaving the screen / out-of-bounds respawn).
 */
public class Fall extends ActionBase {
    private static final Logger log = LoggerFactory.getLogger(Fall.class);

    private static final String PARAMETER_INITIALVX = "InitialVX";
    private static final int DEFAULT_INITIALVX = 0;

    private static final String PARAMETER_INITIALVY = "InitialVY";
    private static final int DEFAULT_INITIALVY = 0;

    private static final String PARAMETER_RESISTANCEX = "ResistanceX";
    private static final double DEFAULT_RESISTANCEX = 0.05;

    private static final String PARAMETER_RESISTANCEY = "ResistanceY";
    private static final double DEFAULT_RESISTANCEY = 0.1;

    private static final String PARAMETER_GRAVITY = "Gravity";
    private static final double DEFAULT_GRAVITY = 2.0;

    private static final String VARIABLE_VELOCITYX = "VelocityX";
    private static final String VARIABLE_VELOCITYY = "VelocityY";

    private double velocityX;
    private double velocityY;
    private double modX;
    private double modY;
    protected double scaling;

    public Fall(final String name, final ResourceBundle schema, final List<Animation> animations,
                final VariableMap context) {
        super(name, schema, animations, context);
    }

    @Override
    public void init(final Mascot mascot) throws VariableException {
        super.init(mascot);

        scaling = Main.getInstance().getSettings().scaling;
        velocityX = getInitialVx() * scaling;
        velocityY = getInitialVy() * scaling;
    }

    @Override
    public boolean hasNext() throws VariableException {
        if (!super.hasNext()) {
            return false;
        }

        final Point anchor = getMascot().getAnchor();
        if (velocityY >= 0 && getEnvironment().getFloor().isOn(anchor)) {
            return false;
        }
        if (getEnvironment().getWall().isOn(anchor)) {
            return false;
        }
        return true;
    }

    @Override
    protected void tick() throws LostGroundException, VariableException {
        final Mascot mascot = getMascot();

        if (velocityX != 0) {
            mascot.setLookRight(velocityX > 0);
        }

        velocityX -= velocityX * getResistanceX();
        velocityY = velocityY - velocityY * getResistanceY() + getGravity() * scaling;

        putVariable(getSchema().getString(VARIABLE_VELOCITYX), velocityX);
        putVariable(getSchema().getString(VARIABLE_VELOCITYY), velocityY);

        modX += velocityX % 1;
        modY += velocityY % 1;

        final int dx = (int) Math.round(velocityX + modX);
        final int dy = (int) Math.round(velocityY + modY);

        modX %= 1;
        modY %= 1;

        final int steps = Math.max(1, Math.max(Math.abs(dx), Math.abs(dy)));

        final Point anchor = mascot.getAnchor();
        final int startX = anchor.x;
        final int startY = anchor.y;
        final MascotEnvironment environment = getEnvironment();

        outer:
        for (int i = 0; i <= steps; i++) {
            final int nextX = startX + dx * i / steps;
            final int nextY = startY + dy * i / steps;

            if (dy > 0) {
                for (int depth = -80; depth <= 0; depth++) {
                    anchor.setLocation(nextX, nextY + depth);
                    if (environment.getFloor(true).isOn(anchor)) {
                        break outer;
                    }
                }
            } else {
                anchor.setLocation(nextX, nextY);
            }

            if (environment.getWall(true).isOn(anchor)) {
                break;
            }
        }

        getAnimation().apply(mascot, getTime());

        // 2026-11-16 硬底边：落地探测漏判时锚点也不越过屏幕底边，防止完全出屏
        final Area screen = environment.getScreen();
        if (screen != null && anchor.y > screen.getBottom()) {
            anchor.y = screen.getBottom();
        }
    }

    @Override
    protected void refreshHotspots() {
        final var lock = getMascot().getHotspotLock();
        lock.writeLock().lock();
        try {
            getMascot().clearHotspots();
        } finally {
            lock.writeLock().unlock();
        }
    }

    private int getInitialVx() throws VariableException {
        return eval(getSchema().getString(PARAMETER_INITIALVX), Number.class, DEFAULT_INITIALVX).intValue();
    }

    private int getInitialVy() throws VariableException {
        return eval(getSchema().getString(PARAMETER_INITIALVY), Number.class, DEFAULT_INITIALVY).intValue();
    }

    private double getResistanceX() throws VariableException {
        return eval(getSchema().getString(PARAMETER_RESISTANCEX), Number.class, DEFAULT_RESISTANCEX).doubleValue();
    }

    private double getResistanceY() throws VariableException {
        return eval(getSchema().getString(PARAMETER_RESISTANCEY), Number.class, DEFAULT_RESISTANCEY).doubleValue();
    }

    private double getGravity() throws VariableException {
        return eval(getSchema().getString(PARAMETER_GRAVITY), Number.class, DEFAULT_GRAVITY).doubleValue();
    }
}
