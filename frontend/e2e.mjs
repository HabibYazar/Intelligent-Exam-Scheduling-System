import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
const browser=await chromium.launch({headless:true});
const page=await browser.newPage();
const base='http://127.0.0.1:8080';
async function signIn(user){
  await page.goto(base);
  await page.getByLabel('Kullanıcı adı').fill(user);
  await page.getByLabel('Şifre').fill('ci-only-test-password');
  await page.getByRole('button',{name:'Giriş yap',exact:true}).click();
}
try{
  await signIn('ci-admin');
  await page.getByRole('heading',{name:'Sınav planlama',exact:true}).waitFor();
  await page.getByRole('navigation').getByRole('button',{name:'Veri yönetimi',exact:true}).click();
  await page.getByRole('button',{name:'Sentetik demo oluştur'}).click();
  await page.locator('#data select option').filter({hasText:'6 sınav · 12 öğrenci'}).waitFor({state:'attached'});
  const demoId=await page.locator('#data select').inputValue();
  await page.getByRole('navigation').getByRole('button',{name:'Salonlar',exact:true}).click();
  await page.getByRole('button',{name:'Salon ekle +'}).click();
  await page.getByLabel('Salon 4 adı').fill('CI-SALON');
  await page.getByLabel('Salon 4 kapasitesi').fill('20');
  await page.getByLabel('Salon 4 yukarı').click();
  await page.getByLabel('Salon 3 yukarı').click();
  await page.getByLabel('Salon 2 yukarı').click();
  assert.equal(await page.getByLabel('Salon 1 adı').inputValue(),'CI-SALON');
  await page.getByRole('navigation').getByRole('button',{name:'Planlama ayarları',exact:true}).click();
  // Newly added rules must expose their settings immediately and allow any fixed course.
  await page.getByRole('combobox',{name:'Yeni kısıt türü'}).selectOption('fixed');
  await page.getByRole('button',{name:'Kısıt ekle +'}).click();
  await page.getByLabel('Sabitlenecek ders').waitFor({state:'visible'});
  await page.getByLabel('Sabitlenecek ders').selectOption('CENG315');
  assert.equal(await page.getByLabel('Sabitlenecek ders').inputValue(),'CENG315');
  await page.getByRole('button',{name:'Kuralı sil'}).click();
  assert.equal(await page.getByLabel('Sabitlenecek ders').count(),0);
  await page.getByLabel('Takvim başlangıç tarihi').fill('2027-01-04');
  await page.getByLabel('Takvim bitiş tarihi').fill('2027-01-08');
  await page.getByLabel('Öğrenci başına günlük maksimum sınav adedi').fill('2');
  await page.getByLabel('Art arda gelen periyotları engelle').check();
  await page.getByRole('button',{name:'Takvim oluştur'}).click();
  await page.getByRole('button',{name:'Takvimi yayımla'}).waitFor({timeout:90000});
  await page.getByRole('button',{name:'Salon görünümü',exact:true}).click();
  await page.getByRole('table',{name:'Salon dağılımı'}).waitFor();
  assert.equal(await page.locator('[data-room-header]').count(),4);
  assert.equal(await page.locator('[data-room-header]').first().getAttribute('data-room-header'),'CI-SALON');
  assert.ok((await page.locator('[data-room-header]').first().innerText()).includes('20 koltuk'));
  assert.equal(await page.locator('.room-timetable tbody tr').count(),4);
  const roomDays=await page.getByLabel('Salon görünümü günü').locator('option').evaluateAll(options=>options.map(o=>o.value));
  assert.equal(roomDays.length,5);
  const roomExams=new Set();
  for(const d of roomDays){
    await page.getByLabel('Salon görünümü günü').selectOption(d);
    for(const exam of await page.locator('.room-timetable [data-exam]').evaluateAll(cards=>cards.map(c=>c.getAttribute('data-exam'))))roomExams.add(exam);
  }
  assert.equal(roomExams.size,6);
  await page.getByLabel('Salon görünümü günü').selectOption(roomDays[0]);
  await page.getByRole('button',{name:'Haftalık',exact:true}).click();
  page.once('dialog',d=>d.accept());
  await page.getByRole('button',{name:'Takvimi yayımla'}).click();
  await page.getByText('Öğrenci ekranına yayımlandı.',{exact:true}).waitFor();
  for(const view of ['week','agenda','room']){
    await page.getByLabel('PDF görünümü').selectOption(view);
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'PDF indir'}).click()]);
    assert.equal(download.suggestedFilename(),'iess-'+view+'.pdf');
    const pdf=await readFile(await download.path());
    assert.equal(pdf.subarray(0,4).toString(),'%PDF');
    assert.equal((pdf.toString('latin1').match(/\/Type\s*\/Page\b/g)||[]).length,5);
    assert.ok(pdf.includes(Buffer.from('/FontFile2')));
  }
  await page.getByLabel('PDF görünümü').selectOption('week');
  for(const format of ['XLSX']){
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:format+' indir'}).click()]);
    assert.ok(download.suggestedFilename().endsWith('.'+format.toLowerCase()));
    const bytes=await readFile(await download.path());
    assert.ok(bytes.length>100);
    assert.equal(bytes.subarray(0,format==='PDF'?4:2).toString(),format==='PDF'?'%PDF':'PK');
  }
  await page.getByRole('navigation').getByRole('button',{name:'İşlem kayıtları',exact:true}).click();
  await page.getByRole('button',{name:'Kayıtları getir'}).click();
  await page.getByText('run.published',{exact:true}).waitFor();
  await page.getByRole('navigation').getByRole('button',{name:'Genel bakış'}).click();
  await page.screenshot({path:'admin-dashboard.png',fullPage:true});
  // Exercise the actual XLSX column mapping flow using a synthetic workbook.
  const workbook=execFileSync('docker',['compose','exec','-T','backend','python','-c',`from openpyxl import Workbook
from io import BytesIO
import sys
w=Workbook()
s=w.active
s.append(['Öğrenci No','Kişi ID','Ders Kodu','Hoca Kodu','Ders Adı'])
s.append(['S1','P1','OS','T1','Operating Systems'])
s.append(['S2','P1','QE','T2','Quality Engineering'])
b=BytesIO()
w.save(b)
sys.stdout.buffer.write(b.getvalue())`]);
  await page.getByRole('navigation').getByRole('button',{name:'Veri yönetimi',exact:true}).click();
  await page.getByLabel('Excel dosyası').setInputFiles({name:'okul.xlsx',mimeType:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',buffer:workbook});
  await page.getByRole('button',{name:'Veriyi aktar',exact:true}).click();
  await page.getByRole('heading',{name:'Sütun eşleştirme'}).waitFor();
  assert.equal(await page.getByLabel('Ortak kişi kimliği',{exact:true}).inputValue(),'1');
  await page.getByLabel('Ortak kişi kimliğinin ÇAP dahil',{exact:false}).check();
  await page.getByRole('button',{name:'Eşleştirmeyi onayla ve aktar'}).click();
  await page.getByRole('heading',{name:'Salon yönetimi',exact:true}).waitFor();
  const mappedId=await page.locator('#data select').inputValue();
  await page.getByRole('navigation').getByRole('button',{name:'Planlama ayarları',exact:true}).click();
  await page.getByLabel('Salon listesi kaynağı').selectOption(demoId);
  await page.getByRole('button',{name:'Salon listesini aktar'}).click();
  await page.getByText('4 salon aktarıldı.',{exact:false}).waitFor();
  await page.getByRole('navigation').getByRole('button',{name:'Salonlar',exact:true}).click();
  assert.equal(await page.getByLabel('Salon 1 adı').inputValue(),'CI-SALON');
  await page.getByRole('button',{name:'Excel listesini geri yükle'}).click();
  await page.getByRole('button',{name:'Salon ekle +'}).click();
  await page.getByLabel('Salon 1 adı').fill('Mapped-Room');
  await page.getByLabel('Salon 1 kapasitesi').fill('30');
  await page.getByRole('navigation').getByRole('button',{name:'Planlama ayarları',exact:true}).click();
  await page.getByLabel('Planlama veri seti').selectOption(demoId);
  await page.getByLabel('Planlama veri seti').selectOption(mappedId);
  await page.getByRole('navigation').getByRole('button',{name:'Salonlar',exact:true}).click();
  assert.equal(await page.getByLabel('Salon 1 adı').inputValue(),'Mapped-Room');
  assert.equal(await page.getByLabel('Salon 1 kapasitesi').inputValue(),'30');
  await page.getByRole('navigation').getByRole('button',{name:'Planlama ayarları',exact:true}).click();
  await page.getByLabel('Takvim başlangıç tarihi').fill('2027-01-04');
  await page.getByLabel('Takvim bitiş tarihi').fill('2027-01-08');
  await page.getByRole('button',{name:'Takvim oluştur'}).click();
  await page.getByRole('button',{name:'Takvimi yayımla'}).waitFor({timeout:90000});
  await page.locator('[data-exam="OS"]').waitFor();
  await page.locator('[data-exam="OS"]').click();
  await page.getByText('Operating Systems',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Mor',exact:true}).click();
  assert.ok((await page.locator('[data-exam="OS"]').getAttribute('class')).includes('color-purple'));
  await page.getByRole('button',{name:'Manuel düzenle',exact:true}).click();
  const from=page.locator('[data-exam="OS"]'),to=page.locator('.slot').filter({has:page.locator('[data-exam="QE"]')});
  await from.dragTo(to);
  await page.locator('.invalid-board').waitFor();
  assert.equal(await page.getByRole('button',{name:'Takvimi yayımla'}).isDisabled(),true);
  await page.getByRole('button',{name:'Taslağı kaydet'}).click();
  await page.getByText('Taslak kaydedildi.',{exact:true}).waitFor();
  await page.getByRole('navigation').getByRole('button',{name:'Planlama ayarları',exact:true}).click();
  await page.getByRole('button',{name:'Takvim oluştur'}).click();
  await page.getByText('Aynı veri ve ayarlardaki doğrulanmış çözüm yeniden açıldı.',{exact:true}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Takvimi yayımla'}).isDisabled(),false);
  // Mapped data has no source rooms. Reopening after reload must restore
  // the saved custom rooms and keep the same-settings solve button usable.
  await page.reload();
  await page.getByRole('heading',{name:'Sınav planlama',exact:true}).waitFor();
  assert.equal(await page.getByRole('heading',{name:'Oturum aç'}).count(),0);
  await page.getByRole('navigation').getByRole('button',{name:'Salonlar',exact:true}).click();
  await page.getByLabel('Salon 1 adı').waitFor();
  assert.equal(await page.getByLabel('Salon 1 adı').inputValue(),'Mapped-Room');
  assert.equal(await page.getByLabel('Salon 1 kapasitesi').inputValue(),'30');
  await page.getByRole('navigation').getByRole('button',{name:'Planlama ayarları',exact:true}).click();
  assert.equal(await page.getByLabel('Takvim başlangıç tarihi').inputValue(),'2027-01-04');
  assert.equal(await page.getByLabel('Takvim bitiş tarihi').inputValue(),'2027-01-08');
  assert.equal(await page.getByRole('button',{name:'Takvim oluştur'}).isEnabled(),true);
  await page.getByRole('button',{name:'Takvim oluştur'}).click();
  await page.getByText('Aynı veri ve ayarlardaki doğrulanmış çözüm yeniden açıldı.',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Çıkış'}).click();
  await page.getByRole('heading',{name:'Oturum aç'}).waitFor();
  await page.reload();
  await page.getByRole('heading',{name:'Oturum aç'}).waitFor();
  await signIn('ci-student');
  await page.getByRole('heading',{name:'Sınavlarım'}).waitFor();
  for(const exam of ['CENG301','CENG315','IE325','IE333'])await page.getByRole('cell',{name:exam,exact:true}).waitFor();
  assert.equal(await page.locator('tbody tr').count(),4);
  await page.reload();
  await page.getByRole('heading',{name:'Sınavlarım'}).waitFor();
  await page.getByRole('cell',{name:'CENG301',exact:true}).waitFor();
  assert.equal(await page.locator('tbody tr').count(),4);
  await page.screenshot({path:'student-portal.png',fullPage:true});
  // Invalid credentials cannot restore a session on reload.
  await page.getByRole('button',{name:'Çıkış'}).click();
  await page.getByRole('heading',{name:'Oturum aç'}).waitFor();
  await page.evaluate(()=>sessionStorage.setItem('iess:session-token:v1','invalid-test-token'));
  await page.reload();
  await page.getByRole('heading',{name:'Oturum aç'}).waitFor();
  assert.equal(await page.evaluate(()=>sessionStorage.getItem('iess:session-token:v1')),null);
  console.log('Browser E2E: publication, downloads, audit and double-major portal passed');
}finally{await browser.close();}
