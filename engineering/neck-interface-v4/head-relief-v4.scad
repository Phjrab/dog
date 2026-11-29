// Felt Maltese V2: corrected concept neck/linkages. Local datum may be rebased. | mm | x = width; y = rear+; z = up
// OpenSCAD F5: edit Board, View and Yaw in Customizer.
// Conceptual clearances, NOT manufacturing or thermal validation.
/* [Assembly] */
board = "jetson"; // [jetson,pi]
view = "cutaway"; // [cutaway,assembled,service,trays,camera_detail,power_detail]
power_pod = false; // external power baseline; optional concept only
camera = true; // one camera behind the right eye
yaw = 0; // [-30:1:30]
pitch = 0; // [-15:1:15]
roll = 0; // [-12:1:12]
part = "all"; // visualization/export selector
vent = "flank"; // [flank,belly]
/* [Editable fit reservations] */
body_w=160; body_d=205; body_h=155;
neck_y=-57; neck_interface=161;
// For V2 neck/head/eye exports set v2_offset=true (V2 CAD base y=-62, pivot z=189).
v2_offset=false; neck_d=64;
tray_w=122; tray_d=106; tray_z=20;
pcb_z=35; pit_depth=12;
pi_w=56; pi_d=85; pi_assembly_h=22;
jet_w=100; jet_d=79; jet_assembly_h=35;
duct_floor=12; duct_top=89; port_plug_depth=30;
hatch_w=132; hatch_h=78;
cam_w=15; cam_h=19.5; cam_d=17.3;
pocket_w=18; pocket_h=23; pocket_d=22;
neck_bore=14; optical_opening=14; // editable envelope, not a measured lens OD
eye_x=25; eye_z=53; lens_y=-54;
pod_w=70; pod_d=44; pod_h=28; pod_y=31; pod_z=99;
power_bulkhead_z=92; jack_y=89; jack_z=109;
jack_hole=10; // provisional circular blank, not a connector spec
$fn=44;
dark=[.13,.21,.28]; rail=[.32,.38,.43]; bodyc=[.94,.92,.84];
green=[.11,.44,.36]; cy=[.20,.70,.83]; fan=[.13,.25,.33];
red=[.80,.31,.22]; yellow=[.97,.65,.20];

bw=board=="pi" ? pi_w:jet_w;
bd=board=="pi" ? pi_d:jet_d;
bh=board=="pi" ? pi_assembly_h:jet_assembly_h;
assert(view=="trays" || (abs(yaw)<=30 && abs(pitch)<=15 && abs(roll)<=12),"Concept pose exceeds visualization targets");
assert(tray_w+4<=hatch_w && duct_top<=duct_floor+hatch_h+3,"Tray/hatch envelope");
assert(tray_w/2+2<body_w/2 && max(pi_d,90.5)/2+12+port_plug_depth<91,"Rear cable 30 mm zone");
assert((board=="jetson"?103:bw)+8<=tray_w && (board=="jetson"?90.5:bd)+6<=tray_d && pcb_z+bh+15<=duct_top,"Board/fan envelope");
assert(pcb_z-(tray_z+3)>=pit_depth,"NVMe clearance below PCB");
assert(!camera || (pocket_w>=cam_w+3 && pocket_h>=cam_h+3 && pocket_d>=cam_d+4),"Camera pocket margin");
assert(neck_bore>=14 && neck_bore<24,"Bore: wire only; connector TO MEASURE");
assert(!power_pod || (power_bulkhead_z>=duct_top+3 && pod_z>=power_bulkhead_z+6),"Power pod above separate barrier");
assert(!power_pod || pow((pod_w+6)/body_w,2)+pow((pod_y+(pod_d+4)/2)/(body_d/2),2)+pow((pod_z+pod_h+2-body_h/2)/(body_h/2),2)<1,"Power pod beyond nominal felt envelope");
module box(x,y,z,a,b,c) {translate([x-a/2,y-b/2,z]) cube([a,b,c]);}
module blob(x,y,z,w,d,h){translate([x,y,z]) scale([w/2,d/2,h/2]) sphere(r=1);}
module cyl(x,y,z,r,h){translate([x,y,z]) cylinder(r=r,h=h);}
module ring(x,y,z,r,i,h){difference(){cyl(x,y,z,r,h);cyl(x,y,z-1,i,h+2);}}

module felt(){
    color(bodyc, view=="assembled" ? .88:.21) difference(){
        blob(0,0,77.5,body_w,body_d,155);
        if(view!="assembled") translate([-100,-108,-2])cube([200,133,160]);
        // reserved rectangular rear service cutout and rigid vent collars
        box(0,32,duct_floor,140,152,hatch_h);
        if (power_pod) {
            box(0,43,power_bulkhead_z,pod_w+8,74,pod_h+9);
            box(0,84,pod_z-2,pod_w+2,33,pod_h+4);
            optic(0,jack_y-7,jack_z,jack_hole,28);
        }
        cyl(0,neck_y,136,40,25); // felt neckline relief around the swept head base
        for(s=[-1,1]) box(s*70,8,24,45,65,38);
    }
}
module yaw_pose(){translate([0,neck_y,0]) rotate([0,0,yaw]) children();}
module pitch_pose(){yaw_pose() translate([0,0,neck_interface]) rotate([pitch,0,0]) children();}
module head_pose(){pitch_pose() rotate([0,roll,0]) children();}

module x_pivot(x,y,z,r,h){
    translate([x,y,z])rotate([0,90,0])cylinder(r=r,h=h);
}
module yaw_stage(){
    color(cy) {
        ring(0,neck_y,126,12.5,neck_bore/2,15);
        ring(0,neck_y,141,28,neck_bore/2,4);
        yaw_pose()for(s=[-1,1]) {
            difference(){
                union(){
                    hull(){box(s*26.5,0,143,7,27,4);box(s*30.5,0,153,7,21,9);}
                    x_pivot(s<0?-34:25,0,161,9,9);
                }
                x_pivot(s<0?-35:15,0,161,4.6,20);
            }
        }
    }
}
module pitch_stage(){
    color(yellow)pitch_pose(){
        for(s=[-1,1]) x_pivot(s<0?-28:18,0,0,4,10);
        difference(){
            union(){
                for(s=[-1,1]){
                    box(s*21,0,-8,4,38,8);
                    box(0,s*17,-7,44,4,10);
                    optic(0,s*16.5-2.5,0,20,5);
                }
            }
            optic(0,-22,0,13,44);
            box(0,0,-10,16,18,13);
        }
    }
}
module roll_stage(){
    color([.13,.72,.57])head_pose(){
        difference(){ optic(0,-19,0,11.5,38);optic(0,-20,0,7,40);box(0,0,-8,7,8,8); }
        for(s=[-1,1]) hull(){box(s*8,-3,2,5,20,3);box(s*12,-3,8,7,21,4);}
    }
}
module gaiter(){
    if(view=="assembled") color(bodyc) head_pose()blob(0,0,-10,85,72,45);
}
module feet_tail(){
    color(bodyc) {
        for(s=[-1,1]){
            hull(){blob(s*37,-55,64,45,50,64);blob(s*38,-69,22,47,49,36);}
            blob(s*39,-79,15,43,56,27);
            blob(s*52,33,43,55,86,72);
            blob(s*49,46,19,53,68,32);
        }
        hull(){blob(0,83,41,31,30,34);blob(9,95,62,30,29,34);}
        hull(){blob(9,95,62,30,29,34);blob(21,96,80,25,23,22);}
    }
}
module optic(x,y,z,d,l){
    translate([x,y,z]) rotate([-90,0,0]) cylinder(d=d,h=l);
}
module cable_link(a,b,r=1.25){
    hull(){translate(a)sphere(r=r,$fn=12);translate(b)sphere(r=r,$fn=12);}
}
module camera_pocket(){
    box(eye_x,lens_y+pocket_d/2,eye_z-pocket_h/2,pocket_w,pocket_d,pocket_h);
    optic(eye_x,-73,eye_z,optical_opening,lens_y+73+6);
    // Additional lower exit, kept out of the PCB envelope.
    box(eye_x,lens_y+14,eye_z-pocket_h/2-10,13,15,11);
}
module head_mount(){
    if(camera) head_pose(){
        color(dark) difference(){
            box(eye_x,lens_y+pocket_d/2,eye_z-pocket_h/2,pocket_w+3,pocket_d,pocket_h+3);
            box(eye_x,lens_y+pocket_d/2+1,eye_z-pocket_h/2-1,pocket_w,pocket_d+3,pocket_h+1);
            optic(eye_x,lens_y-1,eye_z,optical_opening,pocket_d+2);
            box(eye_x,lens_y+14,eye_z-pocket_h/2-1,13,15,4);
        }
        // True supplier overall bounds, image of lens position not implied.
        color(green) box(eye_x,lens_y+cam_d-1.5,eye_z-cam_h/2,cam_w,3,cam_h);
        color(fan) optic(eye_x,lens_y,eye_z,8,cam_d-2); // indicative lens; OD unknown
        color(dark) difference(){
            // Opaque flange masks pocket and board; removable optical trim.
            box(eye_x,lens_y-1,eye_z-(pocket_h+2)/2,pocket_w+2,2,pocket_h+2);
            optic(eye_x,lens_y-2,eye_z,18,2);
            optic(eye_x,lens_y-3,eye_z,optical_opening,4);
        }
    }
}
route=[[eye_x,lens_y+12,eye_z-cam_h/2],[eye_x,lens_y+14,33],[eye_x-6,-31,25],[8,-17,15],[0,-10,9],[0,-9,1],[0,0,0]];
module camera_wire(){
    if(camera) {
        head_pose(){
            color(yellow)for(i=[0:len(route)-2])cable_link(route[i],route[i+1]);
            color(rail)box(17,-31,22,6,6,6); // small pigtail clamp
        }
        // Independently articulated loop from pitch/roll center down to yaw bore.
        yaw_pose() color(yellow){
            cable_link([0,0,neck_interface],[3,3,155]);
            cable_link([3,3,155],[2,1,150]);
            cable_link([2,1,150],[0,0,145]);
            cable_link([0,0,145],[0,0,125]);
        }
        // Route below the Ø14 throat, with detachable service loop to the chassis.
        for(i=[0:3])color(yellow)cable_link(
            [[0,neck_y,125],[0,neck_y,111],[7,neck_y+8,104],[14,neck_y+1,100],[15,neck_y-8,108]][i],
            [[0,neck_y,125],[0,neck_y,111],[7,neck_y+8,104],[14,neck_y+1,100],[15,neck_y-8,108]][i+1]);
        color(rail)box(15,neck_y-8,105,10,8,8); // chassis-side disconnect location, not plug geometry
    }
}
module head(){
    head_pose(){
        color(bodyc,.93) difference(){
            union(){
                blob(0,-4,47,120,110,110);
                for(s=[-1,1]) blob(s*50,0,40,22,74,70);
                blob(0,-41,26,70,45,42);
            }
            if(camera) {
                camera_pocket();
                for(i=[0:len(route)-2]) cable_link(route[i],route[i+1],2);
            }
            if(view=="camera_detail") box(48,0,-13,70,150,124);
            translate([-38, -34, -31])cube([76, 79, 30]); // V4 lower_flange; +2 mm to sampled envelope
            translate([-38, -19, -26])cube([23, 38, 44]); // V4 left_ear; +2 mm to sampled envelope
            translate([15, -19, -26])cube([23, 38, 44]); // V4 right_ear; +2 mm to sampled envelope
        }
        if(part=="all")face_local();
        color(yellow) blob(0,-2,100,28,20,3);
    }
}
module eye_trim(){
    if(camera && view=="assembled")color(bodyc)head_pose()difference(){
        blob(eye_x,lens_y-1.5,eye_z,26,2.6,29);
        optic(eye_x,lens_y-8,eye_z,optical_opening,14);
        translate([eye_x,lens_y-3.2,eye_z]) rotate([-90,0,0]) cylinder(d1=16,d2=optical_opening,h=2.1);
    }
}
module face_local(){
    color(dark){
        blob(0,-64,33,22,14,13);
        blob(-25,-51,53,11.5,8,10);
        if(!camera) blob(25,-51,53,11.5,8,10);
        cable_link([-6,-64,25],[0,-64,23],1.15);
        cable_link([0,-64,23],[6,-64,25],1.15);
    }
}
module neck(){
    color(dark) for(s=[-1,1])
        hull(){ box(s*31,neck_y,duct_top,6,23,3); box(s*25,neck_y,117,6,20,3); }
    color(rail) ring(0,neck_y,120,neck_d/2,9,6);

    color(dark) {ring(0,neck_y,121,18.5,12.5,7); ring(0,neck_y,135,18.5,12.5,7);}
    color(yellow) box(-34,neck_y+21,95,20,34,26); // servo + belt beside axis, schematic
    if(view!="assembled" && part=="all")color(cy,.20) ring(0,neck_y,104,37,36,47);
}
module standoff(x,y,d) {
    color(rail) ring(x,y,tray_z+3,3.5,d/2,pcb_z-tray_z-3);
}
module board_tray(jet){
    // Pi standard mounting rectangle. Jetson drilling omitted; measure actual carrier/feet.
    bx=jet ? jet_w:pi_w; by=jet ? jet_d:pi_d;
    color(jet ? [.31,.55,.75]:[.43,.56,.36]) difference(){
        box(0,0,tray_z,tray_w,tray_d,3);
        box(0,0,tray_z-1,jet ? 68:33,jet ? 65:58,5);
        if(!jet) for(x=[-24.5,24.5],y=[-39,19])cyl(x,y,tray_z-1,1.35,5);
    }
    if(!jet) for(x=[-24.5,24.5],y=[-39,19]) standoff(x,y,2.7);
    // Adjustable Jetson side support lands; no fake hole pattern.
    if(jet) for(s=[-1,1])color(rail) box(s*(bx/2-3),0,tray_z+3,6,by,pcb_z-tray_z-3);
    color(green) box(0,0,pcb_z,bx,by,2);
    color(fan){
        // Pi official cooler footprint shown as 42.5 x 63.5 after board rotation.
        box(0,-5,pcb_z+2,jet ? 60:42.5,jet ? 60:63.5,jet ? 22:11.7);
        cyl(0,-3,pcb_z+(jet?24:13.7),jet ? 20:15,2);
    }
    color(rail) box(0,by/2-5,pcb_z+2,bx-9,10,jet?18:14);
    if(jet)color(red,.50)box(0,0,pcb_z-pit_depth,62,65,pit_depth);
    color(red,.22)box(0,by/2+port_plug_depth/2,pcb_z,bx,port_plug_depth,21);
}
module service_bay(){
    color(dark) {
        box(0,13,duct_floor,140,150,3);
        for(s=[-1,1]) {
            box(s*(tray_w/2+1),14,tray_z-3,5,146,3);
            box(s*(tray_w/2+3.5),14,tray_z,3,146,5);
        }
        // rear hatch perimeter; opening extends down around slide plane
        for(s=[-1,1]) box(s*(hatch_w/2+2.5),93,duct_floor,5,4,hatch_h);
        box(0,93,duct_floor,hatch_w+10,4,3);
        box(0,93,duct_floor+hatch_h-3,hatch_w+10,4,3);
    }
    color(yellow) box(56,75,36,12,9,12); // chassis-side service disconnect / strain relief
    if(view=="assembled")color(rail)box(0,96,duct_floor+2,hatch_w,3,hatch_h-4);
    if(view=="service")color(rail)box(0,157,duct_floor+2,hatch_w,3,hatch_h-4);
}
module grille(s){
    color(dark) difference(){
       box(s*70,8,24,19,65,38);
       for(y=[-17:7:33]) box(s*70,y,28,21,3,30);
    }
}
module ducts(){
    if(vent=="flank"){
        for(s=[-1,1]) grille(s);
        // Cutaway tint shows route reservation, not a fan-direction claim.
        color(cy,.17)intersection(){ box(-40,8,55,65,61,duct_top-55); translate([-80,-25,52])cube([160,70,36]);}
        color(red,.17)box(40,8,55,65,61,duct_top-55);
        if(view=="assembled")color(dark)box(0,8,duct_top-2,140,65,2);
    }else{
        // Belly option: recessed guarded intake/plenum; floor feet add 10 mm stand-off.
        color(dark)difference(){
            box(-30,23,4,51,56,4);
            for(y=[3:6:43])box(-30,y,3,43,3,6);
        }
        color(cy,.23)box(-31,23,8,49,53,8);
        for(x=[-58,58],y=[-45,55])color(dark)box(x,y,0,12,19,10);
        grille(1);
    }
}
module power_bay(){
    if(power_pod){
        // A separate conceptual rear upper pocket. This is not a charger schematic.
        color(dark) {
            box(0,pod_y,power_bulkhead_z,pod_w+8,pod_d+12,3);
            for(s=[-1,1])box(s*(pod_w/2+2),pod_y,power_bulkhead_z+3,3,pod_d+8,16);
        }
        color(yellow) box(0,pod_y,pod_z,pod_w,pod_d,pod_h);
        // Connector, mounted on chassis-fixed bulkhead; upper service hatch separate.
        color(rail)difference(){
            box(0,jack_y,jack_z-9,34,4,18);
            optic(0,jack_y-4,jack_z,jack_hole,8);
        }
        color(cy)difference(){
            optic(0,jack_y+2,jack_z,16,2);
            optic(0,jack_y+1,jack_z,jack_hole,4);
        }
        if(view=="assembled")color(rail)box(0,82,pod_z-2,pod_w+4,3,pod_h+4);
    }
}
module touch_mounts(){
    color(yellow) box(0,39,129,30,18,3); // back touch
    color(dark) box(28,-57,82,14,10,9); // neck angle/index sensor or connector bracket
}
module neck_rebase() translate(v2_offset?[0,-5,28]:[0,0,0]) children();
if(part=="gaiter") neck_rebase() gaiter();
else if(part=="feet") feet_tail();
else if(part=="eyetrim")eye_trim();
else if(part=="face") neck_rebase() head_pose()face_local();
else if(part=="yaw") neck_rebase() yaw_stage();
else if(part=="pitch") neck_rebase() pitch_stage();
else if(part=="roll") neck_rebase() roll_stage();
else if(part=="power") power_bay();
else if(part=="camera") neck_rebase() head_mount();
else if(part=="wire") neck_rebase() camera_wire();
else if(part=="shell") felt();
else if(part=="head") neck_rebase() head();
else if(part=="neck") neck_rebase() neck();
else if(part=="rail") service_bay();
else if(part=="vents") ducts();
else if(part=="sensors") touch_mounts();
else if(part=="plate"&&view=="trays"){
    translate([-73,0,-tray_z])board_tray(false);
    translate([73,0,-tray_z])board_tray(true);
}else if(part=="plate") translate([0,view=="service"?137:12,0])board_tray(board=="jetson");
else if(view=="power_detail"){service_bay();power_bay();ducts();translate([0,12,0])board_tray(board=="jetson");}
else if(view=="camera_detail"){head();head_mount();camera_wire();neck();yaw_stage();pitch_stage();roll_stage();}
else if(view=="trays"){
    translate([-73,0,-tray_z])board_tray(false);
    translate([73,0,-tray_z])board_tray(true);
}else{
    felt(); if(view=="assembled")feet_tail(); gaiter(); head(); head_mount(); eye_trim(); yaw_stage(); pitch_stage(); roll_stage(); if(view!="assembled") camera_wire(); neck(); service_bay(); ducts(); touch_mounts(); power_bay();
    translate([0,view=="service"?137:12,0])board_tray(board=="jetson");
}
