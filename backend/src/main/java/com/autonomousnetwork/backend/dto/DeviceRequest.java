package com.autonomousnetwork.backend.dto;

public record DeviceRequest(
        String deviceName,
        String ipAddress,
        String deviceType,
        String location,
        String status
) {
}
