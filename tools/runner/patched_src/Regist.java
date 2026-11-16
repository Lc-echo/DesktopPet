package com.group_finity.mascot.action;

import com.group_finity.mascot.Main;
import com.group_finity.mascot.Mascot;
import com.group_finity.mascot.animation.Animation;
import com.group_finity.mascot.script.VariableException;
import com.group_finity.mascot.script.VariableMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.List;
import java.util.ResourceBundle;

/**
 * Patched copy of Regist from DesktopPet.jar (2026-11-15):
 * re-clamps screen bounds when resisting animation swaps image anchors while held
 * against the bottommost screen edge.
 */
public class Regist extends ActionBase {
    private static final Logger log = LoggerFactory.getLogger(Regist.class);

    private static final String PARAMETER_OFFSETX = "OffsetX";
    private static final int DEFAULT_OFFSETX = 0;

    private static final String PARAMETER_OFFSETTYPE = "OffsetType";
    private static final String DEFAULT_OFFSETTYPE = "ImageAnchor";

    private double scaling;

    public Regist(final String name, final ResourceBundle schema, final List<Animation> animations, final VariableMap context) {
        super(name, schema, animations, context);
    }

    @Override
    public void init(final Mascot mascot) throws VariableException {
        super.init(mascot);
        scaling = Main.getInstance().getSettings().scaling;
    }

    @Override
    public boolean hasNext() throws VariableException {
        if (!super.hasNext()) {
            return false;
        }
        int offsetX = (int) Math.round(getOffsetX() * scaling);
        if (getOffsetType().equals(getSchema().getString("Origin"))) {
            offsetX = getMascot().getImage().getCenter().x - offsetX;
        }
        // 阈值放宽到 15：挣扎期间鼠标小幅移动不中断挣扎动作
        return Math.abs(getEnvironment().getCursor().getX() - getMascot().getAnchor().x + offsetX) < 15;
    }

    @Override
    protected void tick() throws LostGroundException, VariableException {
        getMascot().setDragging(true);
        getAnimation().apply(getMascot(), getTime());
        getMascot().clampDraggedToScreen();

        if (getTime() + 1 >= getAnimation().getDuration()) {
            getMascot().setLookRight(Math.random() < 0.5);
            throw new LostGroundException("Mascot finished Regist action");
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

    private String getOffsetType() throws VariableException {
        return eval(getSchema().getString(PARAMETER_OFFSETTYPE), String.class, DEFAULT_OFFSETTYPE);
    }
}
