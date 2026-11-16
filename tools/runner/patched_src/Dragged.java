package com.group_finity.mascot.action;

import com.group_finity.mascot.Main;
import com.group_finity.mascot.Mascot;
import com.group_finity.mascot.animation.Animation;
import com.group_finity.mascot.environment.Location;
import com.group_finity.mascot.script.VariableException;
import com.group_finity.mascot.script.VariableMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.awt.Point;
import java.util.List;
import java.util.ResourceBundle;

/**
 * Patched copy of Dragged from DesktopPet.jar (2026-11-15):
 * clamps the mascot within screen bounds while dragging so the bottommost screen
 * edge blocks downward dragging instead of allowing off-screen clipping/respawn.
 */
public class Dragged extends ActionBase {
    private static final Logger log = LoggerFactory.getLogger(Dragged.class);

    private static final String PARAMETER_OFFSETX = "OffsetX";
    private static final int DEFAULT_OFFSETX = 0;

    private static final String PARAMETER_OFFSETY = "OffsetY";
    private static final int DEFAULT_OFFSETY = 120;

    private static final String PARAMETER_OFFSETTYPE = "OffsetType";
    private static final String DEFAULT_OFFSETTYPE = "ImageAnchor";

    private static final String VARIABLE_FOOTX = "FootX";
    private static final String VARIABLE_FOOTDX = "FootDX";

    private double footX;
    private double footDx;
    private int timeToResist;
    private double scaling;

    public Dragged(final String name, final ResourceBundle schema, final List<Animation> animations, final VariableMap context) {
        super(name, schema, animations, context);
    }

    @Override
    public void init(final Mascot mascot) throws VariableException {
        super.init(mascot);

        scaling = Main.getInstance().getSettings().scaling;
        footX = getEnvironment().getCursor().getX() + (int) Math.round(getOffsetX() * scaling);
        // 2026-11-16 按 owner 要求提前：静止拎约 1.5 秒(初始 28 tick，含随机延长期望 37 tick)进入挣扎
        timeToResist = 28;
    }

    @Override
    public boolean hasNext() throws VariableException {
        return super.hasNext() && getTime() < timeToResist;
    }

    @Override
    protected void tick() throws VariableException {
        getMascot().setLookRight(false);
        getMascot().setDragging(true);
        getEnvironment().refreshWorkArea();

        final Location cursor = getEnvironment().getCursor();
        int offsetX = (int) Math.round(getOffsetX() * scaling);
        int offsetY = (int) Math.round(getOffsetY() * scaling);
        if (getOffsetType().equals(getSchema().getString("Origin"))) {
            offsetX = getMascot().getImage().getCenter().x - offsetX;
            offsetY = getMascot().getImage().getCenter().y - offsetY;
        }

        final Point anchor = getMascot().getAnchor();
        // 阈值放宽到 15：小幅移动不重置挣扎计时，只有真正拖动才重新计时
        if (Math.abs(cursor.getX() + offsetX - anchor.x) >= 15) {
            setTime(0);
        }

        final int newX = cursor.getX();
        footDx = (footDx + (newX - footX) * 0.1) * 0.8;
        footX += footDx;

        putVariable(getSchema().getString(VARIABLE_FOOTDX), footDx);
        putVariable(getSchema().getString(VARIABLE_FOOTX), footX);

        getAnimation().apply(getMascot(), getTime());
        anchor.setLocation(cursor.getX() + offsetX, cursor.getY() + offsetY);
        getMascot().clampDraggedToScreen();

        if (getTime() == timeToResist - 1 && Math.random() >= 0.1) {
            timeToResist++;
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

    private int getOffsetX() throws VariableException {
        return eval(getSchema().getString(PARAMETER_OFFSETX), Number.class, DEFAULT_OFFSETX).intValue();
    }

    private int getOffsetY() throws VariableException {
        return eval(getSchema().getString(PARAMETER_OFFSETY), Number.class, DEFAULT_OFFSETY).intValue();
    }

    private String getOffsetType() throws VariableException {
        return eval(getSchema().getString(PARAMETER_OFFSETTYPE), String.class, DEFAULT_OFFSETTYPE);
    }
}
