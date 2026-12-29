/* Offline Melexis conversion for a single sensor subpage per record.
   The input is a sequence of little-endian EEPROM, RAM and ambient data. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <MLX90640_API.h>
#include <MLX90640_I2C_Driver.h>

/* Offline calibration never reads a device. */
int MLX90640_I2CGeneralReset(void) { return -1; }
int MLX90640_I2CRead(uint8_t a, uint16_t b, uint16_t n, uint16_t *p) { return -1; }
int MLX90640_I2CWrite(uint8_t a, uint16_t b, uint16_t d) { return -1; }

int main(void) {
    uint16_t ee[834], frame[834];
    float ambient;
    while (fread(ee, sizeof(ee), 1, stdin) == 1) {
        if (fread(frame, sizeof(frame), 1, stdin) != 1 ||
            fread(&ambient, sizeof(ambient), 1, stdin) != 1) return 1;
        paramsMLX90640 params;
        if (MLX90640_ExtractParameters(ee, &params) != 0) return 2;
        float output[768];
        for (int i=0; i<768; ++i) output[i] = NAN;
        MLX90640_CalculateTo(frame, &params, .95f, ambient, output);
        if (fwrite(output, sizeof(output), 1, stdout) != 1) return 3;
    }
    return ferror(stdin) ? 4 : 0;
}
