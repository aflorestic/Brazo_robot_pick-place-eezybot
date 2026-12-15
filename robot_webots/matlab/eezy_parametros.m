function P = eezy_parametros()
%EEZY_PARAMETROS  Geometria y limites del EEZYbotARM MK1 (medidos en el ensamblaje de Onshape).
%   P = eezy_parametros() devuelve una estructura con todas las constantes.
%   Unidades: metros y radianes.
%
%   Variables articulares:
%     q1  giro de la base (eje vertical)
%     q2  angulo del brazo principal 004 respecto a la horizontal
%     q3  angulo del brazo horizontal 005 respecto al 004 (beta = q2 + q3 es su angulo absoluto)
%     q4  apertura de cada dedo de la pinza (no cambia la posicion del TCP)

P.d1    = 0.065900;     % altura del eje del hombro sobre la mesa
P.L1    = 0.080009;     % brazo principal 004 (hombro -> codo)
P.L2    = 0.079988;     % brazo horizontal 005 (codo -> union con la pinza)
P.offx  = 0.051593;     % TCP respecto a la union 005-pinza, hacia delante
P.offz  = -0.019606;    % ... y hacia abajo
P.offy  = -0.001930;    % desfase lateral del TCP respecto al plano del brazo
P.a4    = hypot(P.offx, P.offz);    % "eslabon" pasivo de la pinza (55.19 mm)
P.phi4  = atan2(P.offz, P.offx);    % su inclinacion fija (-20.81 grados)
P.d4    = -P.offy;                  % 1.93 mm

% limites articulares (iguales a los del controlador de Webots)
P.lim.q1   = deg2rad([-110 110]);
P.lim.q2   = deg2rad([35 125]);
P.lim.q3   = deg2rad([-160 -10]);   % los brazos no se pliegan ni se alinean del todo
P.lim.beta = deg2rad([-75 35]);     % beta = q2 + q3
P.lim.q4   = deg2rad([-3 25]);

% postura del ensamblaje de Onshape
P.home = deg2rad([0 72 -77.006]);

% Puntos de articulacion del mecanismo en el plano del brazo [x z] (m), postura inicial de Onshape.
% Sirven para el analisis de movilidad (Grubler-Kutzbach) con la geometria real.
P.pt.S  = [ 0.000000  0.065900];   % hombro: torre - 004 - 002 (coaxiales)
P.pt.EL = [ 0.024724  0.141993];   % codo: 004 - 005 - 006 (coaxiales)
P.pt.L  = [-0.034867  0.068950];   % extremo de la palanca 002 - biela 003a
P.pt.X  = [-0.010143  0.145044];   % biela 003a - cola del brazo horizontal 005
P.pt.E  = [-0.036100  0.083130];   % oreja trasera de la torre - biela 003b
P.pt.D  = [-0.011376  0.159223];   % biela 003b - triangulo 006
P.pt.C  = [ 0.034881  0.159215];   % triangulo 006 - biela 003c
P.pt.F  = [ 0.104407  0.135013];   % brazo horizontal 005 - soporte de pinza 012
P.pt.G  = [ 0.114564  0.152234];   % biela 003c - soporte de pinza 012
end
